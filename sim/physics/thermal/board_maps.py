#!/usr/bin/env python3
# board heat map from a kicad board: a layered ("2.5D") steady-state heat solve on the real copper
#
# what it does, in order:
#   1. draws every copper layer of the board into a grid (tracks, pads, filled zones, vias)
#   2. optional dc step: pushes the supply currents through the power copper and gets the voltage drop,
#      the current density and the heat the copper itself makes (joule heating)
#   3. puts each part's dissipation on its footprint, lets the heat spread sideways through the copper,
#      down through the laminate and vias, and off both faces into still air
#   4. crosstalk: for every signal track, how close its nearest foreign neighbour runs compared with the
#      height above the reference plane; coupling = 1 / (1 + (gap / height)^2), the usual rule of thumb
#   5. writes clean pictures (temperature rise, per-layer spread, supply voltage drop, current density,
#      crosstalk) and one self-contained 3d layer viewer (html) with the maps lit up on the copper
#
# model limits: the grid is one node per copper layer and cell, parts are flat heat patches (no package model),
# air cooling is one coefficient per face. expect about +/-25 percent on temperature rise; use it to find the hot
# spots and compare layout options, not to sign off a junction temperature
#
# usage (needs kicad's pcbnew python, numpy, scipy, pillow, matplotlib):
#   ~/.venvs/mcb/bin/python board_maps.py backplane.json

import json
import math
import os
import sys

import numpy as np
import pcbnew
import scipy.sparse as sp
import scipy.sparse.linalg as spla
import scipy.ndimage as ndi
import base64, io, re
from PIL import Image, ImageDraw

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm

K_CU, K_FR4_XY, K_FR4_Z = 390.0, 0.8, 0.3      # W/m/K
RHO_CU = 1.72e-8                                # ohm m
SS = 4                                          # raster oversampling per cell side
mm = pcbnew.ToMM

INK, MUTED, GRID = '#14171b', '#5a626d', '#d5d9df'
HEAT = LinearSegmentedColormap.from_list('heat', ['#fff8e7', '#fde0a0', '#f9b24b', '#ec7a2c', '#c9401f', '#8a1c14', '#4a0c0a'])
VIOLET = LinearSegmentedColormap.from_list('violet', ['#f4f0fa', '#d9c8f0', '#b592e0', '#8e5bc9', '#6a32a8', '#47197d', '#260a4d'])
COOL = LinearSegmentedColormap.from_list('cool', ['#f3f7fb', '#cfe0f0', '#93bbdd', '#4f8fc4', '#24639f', '#123f70', '#081f3d'])


class Raster:
    # copper drawn with pillow at SS x the cell resolution, read back as a 0..1 copper fraction per cell
    def __init__(self, box, cell):
        self.x0, self.y0, self.x1, self.y1 = box
        self.cell = cell
        self.nx = int(math.ceil((self.x1 - self.x0) / cell)); self.ny = int(math.ceil((self.y1 - self.y0) / cell))
        self.s = SS / cell

    def new(self):
        im = Image.new('L', (self.nx * SS, self.ny * SS), 0)
        return im, ImageDraw.Draw(im)

    def px(self, x, y):
        return ((x - self.x0) * self.s, (y - self.y0) * self.s)

    def frac(self, im):
        a = np.asarray(im, dtype=np.float32) / 255.0
        return a.reshape(self.ny, SS, self.nx, SS).mean(axis=(1, 3))

    def cell_of(self, x, y):
        return min(self.nx - 1, max(0, int((x - self.x0) / self.cell))), min(self.ny - 1, max(0, int((y - self.y0) / self.cell)))


def draw_poly_set(R, d, ps):
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        pts = [R.px(mm(o.CPoint(k).x), mm(o.CPoint(k).y)) for k in range(o.PointCount())]
        if len(pts) >= 3:
            d.polygon(pts, fill=255)
        for h in range(ps.HoleCount(i)):
            ho = ps.Hole(i, h)
            hp = [R.px(mm(ho.CPoint(k).x), mm(ho.CPoint(k).y)) for k in range(ho.PointCount())]
            if len(hp) >= 3:
                d.polygon(hp, fill=0)


def copper_layers(b, R, layers, nets=None):
    # one copper-fraction array per layer; nets: only copper of these nets (for the dc step)
    out = {}
    for ly in layers:
        lid = b.GetLayerID(ly)
        im, d = R.new()
        # zones first: their holes must not erase tracks drawn later
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid):
                continue
            if nets is not None and z.GetNetname() not in nets:
                continue
            zim, zd = R.new()
            draw_poly_set(R, zd, z.GetFilledPolysList(lid))
            im.paste(255, mask=zim)
        d = ImageDraw.Draw(im)
        for t in b.GetTracks():
            if nets is not None and t.GetNetname() not in nets:
                continue
            if t.Type() == pcbnew.PCB_VIA_T:
                x, y = R.px(mm(t.GetPosition().x), mm(t.GetPosition().y)); r = mm(t.GetWidth(lid)) / 2 * R.s
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
            elif t.GetLayer() == lid:
                a = R.px(mm(t.GetStart().x), mm(t.GetStart().y)); c = R.px(mm(t.GetEnd().x), mm(t.GetEnd().y)); w = mm(t.GetWidth()) * R.s
                d.line([a, c], fill=255, width=max(1, int(round(w))))
                for p in (a, c):
                    d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=255)
        for f in b.GetFootprints():
            for p in f.Pads():
                if not p.IsOnLayer(lid) or (nets is not None and p.GetNetname() not in nets):
                    continue
                bb = p.GetBoundingBox()
                a = R.px(mm(bb.GetX()), mm(bb.GetY())); c = R.px(mm(bb.GetRight()), mm(bb.GetBottom()))
                if p.GetShape(lid) == pcbnew.PAD_SHAPE_CIRCLE:
                    d.ellipse([a[0], a[1], c[0], c[1]], fill=255)
                else:
                    d.rectangle([a[0], a[1], c[0], c[1]], fill=255)
        out[ly] = R.frac(im)
    return out


def board_mask(b, R):
    # cells inside the board outline (bounding box of the edge cuts; fine for rectangular boards)
    e = b.GetBoardEdgesBoundingBox()
    X = R.x0 + (np.arange(R.nx) + 0.5) * R.cell; Y = R.y0 + (np.arange(R.ny) + 0.5) * R.cell
    return (X[None, :] >= mm(e.GetX())) & (X[None, :] <= mm(e.GetRight())) & (Y[:, None] >= mm(e.GetY())) & (Y[:, None] <= mm(e.GetBottom()))


def barrels(b, R, plate_um):
    # copper cross-section (m2) of plated barrels per cell: vias and plated component holes
    A = np.zeros((R.ny, R.nx))
    t = plate_um * 1e-6
    for v in b.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T:
            i, j = R.cell_of(mm(v.GetPosition().x), mm(v.GetPosition().y)); A[j, i] += math.pi * mm(v.GetDrill()) * 1e-3 * t
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0:
                i, j = R.cell_of(mm(p.GetPosition().x), mm(p.GetPosition().y)); A[j, i] += math.pi * mm(p.GetDrillSize().x) * 1e-3 * t
    return A


def lap2d(G, mask, ids=None):
    # sparse conductance matrix of a sheet: G is the sheet conductance per cell (per square), harmonic mean between
    # neighbours; returns the coo triplets on the full ny*nx index space
    ny, nx = G.shape
    idx = np.arange(ny * nx).reshape(ny, nx)
    rows, cols, vals = [], [], []
    for a, bq in ((slice(None), slice(0, nx - 1)), ):
        ga, gb = G[:, :-1], G[:, 1:]
        g = np.where((ga > 0) & (gb > 0) & mask[:, :-1] & mask[:, 1:], 2 * ga * gb / (ga + gb + 1e-30), 0.0)
        if ids is not None: g = np.where(ids[:, :-1] == ids[:, 1:], g, 0.0)
        ia, ib = idx[:, :-1].ravel(), idx[:, 1:].ravel(); g = g.ravel()
        rows += [ia, ib, ia, ib]; cols += [ib, ia, ia, ib]; vals += [-g, -g, g, g]
    ga, gb = G[:-1, :], G[1:, :]
    g = np.where((ga > 0) & (gb > 0) & mask[:-1, :] & mask[1:, :], 2 * ga * gb / (ga + gb + 1e-30), 0.0)
    if ids is not None: g = np.where(ids[:-1, :] == ids[1:, :], g, 0.0)
    ia, ib = idx[:-1, :].ravel(), idx[1:, :].ravel(); g = g.ravel()
    rows += [ia, ib, ia, ib]; cols += [ib, ia, ia, ib]; vals += [-g, -g, g, g]
    return np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)


def fp_box(f):
    cy = f.GetCourtyard(pcbnew.F_CrtYd if not f.IsFlipped() else pcbnew.B_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox()
    return mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())


def pad_cells(b, R, ref, nets=None, numbers=None):
    f = b.FindFootprintByReference(ref)
    if f is None:
        raise SystemExit('no footprint ' + ref)
    out = []
    for p in f.Pads():
        if (nets is None or p.GetNetname() in nets) and (numbers is None or p.GetNumber() in numbers):
            out.append(R.cell_of(mm(p.GetPosition().x), mm(p.GetPosition().y)) + (p.GetNetname(),))
    return out


def dc_solve(b, R, cfg, stack, inside):
    # supply path on one layer: current in at the source pads, out at the load pads, lumped parts (fuse, shunts)
    # bridge their two pads. returns volts, current density (A per mm of copper width) and heat (W per cell)
    dc = cfg['dc']
    ly = dc['layer']; nets = set(dc['nets'])
    # one raster per net, so copper of two nets that share a cell is never joined
    per = np.stack([copper_layers(b, R, [ly], {n_})[ly] for n_ in dc['nets']])
    ids = per.argmax(axis=0); f = per.max(axis=0)
    netid = {n_: k for k, n_ in enumerate(dc['nets'])}
    t = stack[ly]['cu_um'] * 1e-6
    G = np.where(f > 0.02, f * t / RHO_CU, 0.0)             # siemens per square
    ny, nx = G.shape; n = ny * nx
    r, c, v = lap2d(G, inside, ids)
    rows, cols, vals = [r], [c], [v]
    rhs = np.zeros(n)
    idx = lambda i, j: j * nx + i
    def on_copper(i, j, net=None):
        # nearest cell with copper of the pad's own net
        ok = lambda a, bq: G[bq, a] > 0 and (net is None or ids[bq, a] == netid[net])
        if ok(i, j): return i, j
        best = None
        for dj in range(-6, 7):
            for di in range(-6, 7):
                a, bq = i + di, j + dj
                if 0 <= a < nx and 0 <= bq < ny and ok(a, bq) and (best is None or di * di + dj * dj < best[0]): best = (di * di + dj * dj, a, bq)
        if best is None: raise SystemExit('no supply copper near cell %d,%d' % (i, j))
        return best[1], best[2]
    for br in dc.get('bridges', []):
        A = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, br['ref']) if nname == br['a']]
        Bc = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, br['ref']) if nname == br['b']]
        if not A or not Bc: raise SystemExit('bridge %s: pads not found' % br['ref'])
        g = 1.0 / br['ohm'] / (len(A) * len(Bc))
        for a in A:
            for q in Bc:
                ia, ib = idx(*a), idx(*q)
                rows.append(np.array([ia, ib, ia, ib])); cols.append(np.array([ib, ia, ia, ib])); vals.append(np.array([-g, -g, g, g]))
    total = 0.0
    for ld in dc['loads']:
        cells = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, ld['ref'], nets, ld.get('pads'))]
        if not cells: raise SystemExit('load %s: no pads on the supply nets' % ld['ref'])
        for a in cells: rhs[idx(*a)] -= ld['amp'] / len(cells)
        total += ld['amp']
    src = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, dc['source']['ref'], nets, dc['source'].get('pads'))]
    if not src: raise SystemExit('dc source pads not found')
    M = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    # fix the source pads at the supply voltage, drop cells without copper
    live = np.zeros(n, bool); live[(G > 0).ravel()] = True
    fixed = np.zeros(n, bool)
    for a in src: fixed[idx(*a)] = True
    free = live & ~fixed
    V = np.full(n, np.nan); V[fixed] = dc['volt']
    # only the copper that is electrically tied to the source matters; islands get a tiny leak so the matrix solves
    Aff = M[free][:, free] + sp.identity(int(free.sum())) * 1e-9
    bvec = rhs[free] - M[free][:, fixed] @ V[fixed]
    V[free] = spla.spsolve(Aff.tocsc(), bvec)
    V = V.reshape(ny, nx)
    Vz = np.where(np.isnan(V), 0.0, V)
    # current per cell edge -> density and heat
    def flow(ga, gb, va, vb, ia_, ib_):
        g = np.where((ga > 0) & (gb > 0) & (ia_ == ib_), 2 * ga * gb / (ga + gb + 1e-30), 0.0)
        return g * (va - vb)
    Ix = flow(G[:, :-1], G[:, 1:], Vz[:, :-1], Vz[:, 1:], ids[:, :-1], ids[:, 1:]); Iy = flow(G[:-1, :], G[1:, :], Vz[:-1, :], Vz[1:, :], ids[:-1, :], ids[1:, :])
    P = np.zeros((ny, nx)); J = np.zeros((ny, nx))
    px = Ix * (Vz[:, :-1] - Vz[:, 1:]); py = Iy * (Vz[:-1, :] - Vz[1:, :])
    P[:, :-1] += px / 2; P[:, 1:] += px / 2; P[:-1, :] += py / 2; P[1:, :] += py / 2
    jx = np.zeros((ny, nx)); jy = np.zeros((ny, nx))
    jx[:, :-1] += np.abs(Ix) / 2; jx[:, 1:] += np.abs(Ix) / 2; jy[:-1, :] += np.abs(Iy) / 2; jy[1:, :] += np.abs(Iy) / 2
    wmm = np.maximum(f, 0.05) * R.cell                       # copper width inside the cell, mm
    J = np.hypot(jx, jy) / wmm
    J[G <= 0] = np.nan
    lumped = []
    for br in dc.get('bridges', []):
        A = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, br['ref']) if nname == br['a']]
        Bc = [on_copper(i, j, nname) for i, j, nname in pad_cells(b, R, br['ref']) if nname == br['b']]
        dv = np.mean([Vz[j, i] for i, j in A]) - np.mean([Vz[j, i] for i, j in Bc])
        lumped.append((br['ref'], dv / br['ohm'], dv * dv / br['ohm']))
    return dict(V=V, J=J, P=P, f=f, total=total, lumped=lumped, src=src)


def thermal_solve(b, R, cfg, stack, cu, inside, extra_heat):
    layers = list(stack)
    ny, nx = inside.shape; n1 = ny * nx; N = n1 * len(layers)
    area = (R.cell * 1e-3) ** 2
    rows, cols, vals = [], [], []
    diag = np.zeros(N); q = np.zeros(N)
    for k, ly in enumerate(layers):
        s = stack[ly]
        G = cu[ly] * K_CU * s['cu_um'] * 1e-6 + K_FR4_XY * s['slab_mm'] * 1e-3
        r, c, v = lap2d(G, inside)
        rows.append(r + k * n1); cols.append(c + k * n1); vals.append(v)
    A_bar = barrels(b, R, cfg.get('plating_um', 20))
    for k in range(len(layers) - 1):
        d = stack[layers[k]]['below_mm'] * 1e-3
        g = (K_FR4_Z * area / d + K_CU * A_bar / d) * inside
        g = g.ravel(); ia = np.arange(n1) + k * n1; ib = ia + n1
        rows += [ia, ib, ia, ib]; cols += [ib, ia, ia, ib]; vals += [-g, -g, g, g]
    h = cfg['air']['h_top'], cfg['air']['h_bottom']
    diag[:n1] += h[0] * area * inside.ravel(); diag[-n1:] += h[1] * area * inside.ravel()
    parts = []
    for ref, w in cfg['parts'].items():
        f = b.FindFootprintByReference(ref)
        if f is None: raise SystemExit('no footprint ' + ref)
        x0, y0, x1, y1 = fp_box(f)
        i0, j0 = R.cell_of(x0, y0); i1, j1 = R.cell_of(x1, y1)
        k = len(layers) - 1 if f.IsFlipped() else 0
        m = np.zeros((ny, nx)); m[j0:j1 + 1, i0:i1 + 1] = 1.0; m *= inside
        q[k * n1:(k + 1) * n1] += (m * (w / max(m.sum(), 1))).ravel()
        parts.append((ref, w, k, (i0, j0, i1, j1), f.GetValue()))
    for ly, P in extra_heat.items():
        k = layers.index(ly); q[k * n1:(k + 1) * n1] += np.nan_to_num(P).ravel()
    out_mask = np.tile(~inside.ravel(), len(layers))
    diag[out_mask] += 1.0                                    # cells off the board: pinned to ambient
    M = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N)).tocsr() + sp.diags(diag)
    T = spla.spsolve(M.tocsc(), q)
    T = T.reshape(len(layers), ny, nx)
    for k in range(len(layers)): T[k][~inside] = np.nan
    loss_top = h[0] * area * np.nan_to_num(T[0]); loss_bot = h[1] * area * np.nan_to_num(T[-1])
    return T, parts, q.sum(), loss_top.sum() + loss_bot.sum()


def crosstalk(b, R, cfg, layers):
    # per layer: coupling 0..1 on every signal-track pixel, plus the strongest net pairs
    xt = cfg['crosstalk']; skip = re.compile(xt['skip']); hmm = xt['height_mm']
    fine = R.cell / SS                                   # raster pixel, mm
    names = sorted({t.GetNetname() for t in b.GetTracks() if t.GetNetname() and not skip.search(t.GetNetname())})
    # the two halves of a differential pair are meant to couple: give them one id so they never count
    def base(n_):
        m_ = re.match(r'^(.*?)(_?)([PN])$', n_)
        if m_ and (m_.group(1) + m_.group(2) + ('N' if m_.group(3) == 'P' else 'P')) in nameset: return m_.group(1) + m_.group(2) + '(pair)'
        return n_
    nameset = set(names); groups = sorted({base(n_) for n_ in names})
    gid = {g_: k + 1 for k, g_ in enumerate(groups)}
    nid = {n_: gid[base(n_)] for n_ in names}
    names = groups
    speed = np.ones(len(names) + 1, np.float32)
    for k_, n_ in enumerate(names):
        for pat_, f_ in xt.get('speed', []):
            if re.search(pat_, n_): speed[k_ + 1] = f_; break
    out = {}; pairs = {}
    for ly in layers:
        lid = b.GetLayerID(ly)
        ids = Image.new('I', (R.nx * SS, R.ny * SS), 0); d = ImageDraw.Draw(ids)
        wim = Image.new('F', (R.nx * SS, R.ny * SS), 0.0); dw = ImageDraw.Draw(wim)
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != lid or t.GetNetname() not in nid: continue
            a_ = R.px(mm(t.GetStart().x), mm(t.GetStart().y)); c_ = R.px(mm(t.GetEnd().x), mm(t.GetEnd().y)); w = max(1, int(round(mm(t.GetWidth()) * R.s)))
            d.line([a_, c_], fill=nid[t.GetNetname()], width=w); dw.line([a_, c_], fill=float(w), width=w)
        I = np.asarray(ids, dtype=np.int32); Wd = np.asarray(wim, dtype=np.float32)
        gap = np.full(I.shape, np.inf, np.float32); other = np.zeros(I.shape, np.int32)
        hi = np.where(I > 0, I, 0); lo = np.where(I > 0, I, 1 << 30)
        own = I > 0
        for r in range(1, int(xt.get('reach_mm', 1.5) / fine) + 1):
            mx = ndi.maximum_filter(hi, size=2 * r + 1); mn = ndi.minimum_filter(lo, size=2 * r + 1)
            f1 = own & (mx != I) & np.isinf(gap); f2 = own & (mn != I) & np.isinf(gap) & ~f1
            gap[f1] = r * fine; other[f1] = mx[f1]
            gap[f2] = r * fine; other[f2] = mn[f2]
        k = np.where(own & np.isfinite(gap), 1.0 / (1.0 + (gap / hmm) ** 2), 0.0).astype(np.float32)
        # a neighbour only disturbs when it switches: scale by how lively the aggressor net is (1 fast, 0 static)
        k *= speed[other]
        k[~own] = np.nan
        out[ly] = k
        # pair score: coupling summed along the track (pixel area / track width = length), in mm
        sel = own & np.isfinite(gap)
        if not sel.any(): continue
        a_ids, b_ids = I[sel], other[sel]; wgt = (k[sel] * fine / np.maximum(Wd[sel], 1.0))
        key = a_ids.astype(np.int64) * 100000 + b_ids
        u, inv = np.unique(key, return_inverse=True); sc = np.bincount(inv, weights=wgt)
        ln = np.bincount(inv, weights=fine / np.maximum(Wd[sel], 1.0)); gm = np.full(len(u), np.inf); np.minimum.at(gm, inv, gap[sel])
        for uu, s_, l_, g_ in zip(u, sc, ln, gm):
            pairs[(names[uu // 100000 - 1], names[uu % 100000 - 1], ly)] = (float(s_), float(l_), float(g_))
    return out, pairs


def png_b64(arr8):
    bio = io.BytesIO(); Image.fromarray(arr8).save(bio, format='PNG', optimize=True)
    return base64.b64encode(bio.getvalue()).decode()


def q8(a, vmin, vmax, log=False):
    # value grid -> 8 bit, 0 = no data
    x = np.array(a, dtype=np.float64)
    if log: x = np.log10(np.maximum(np.nan_to_num(x, nan=vmin), vmin)); lo, hi = math.log10(vmin), math.log10(vmax)
    else: lo, hi = vmin, vmax
    q = np.clip((np.nan_to_num(x) - lo) / (hi - lo + 1e-30), 0, 1) * 254 + 1
    q[np.isnan(a)] = 0
    return q.astype(np.uint8)


def write_viewer(path, name, R, layers, cu_fine, modes, notes):
    # one self-contained page: the copper layers stacked in 3d, each lit by the chosen map
    data = {'name': name, 'w': R.x1 - R.x0, 'h': R.y1 - R.y0, 'layers': layers, 'copper': [png_b64(c) for c in cu_fine], 'modes': modes, 'notes': notes}
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'viewer.html')).read()
    open(path, 'w').write(tpl.replace('/*DATA*/', 'const DATA = ' + json.dumps(data) + ';'))


def base_axes(R, title, sub, inside):
    w = R.x1 - R.x0; hgt = R.y1 - R.y0
    fig = plt.figure(figsize=(13.5, 13.5 * hgt / w + 1.7), dpi=140)
    ax = fig.add_axes([0.045, 0.07, 0.86, 0.80])
    ax.set_xlim(R.x0, R.x1); ax.set_ylim(R.y1, R.y0); ax.set_aspect('equal')
    for s in ax.spines.values(): s.set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8, length=3); ax.set_xlabel('mm', color=MUTED, fontsize=8)
    fig.text(0.045, 0.955, title, fontsize=15, fontweight='bold', color=INK, ha='left', va='top')
    fig.text(0.045, 0.915, sub, fontsize=9.5, color=MUTED, ha='left', va='top')
    return fig, ax


def outlines(b, ax, big_only=True):
    for f in b.GetFootprints():
        x0, y0, x1, y1 = fp_box(f)
        if big_only and (x1 - x0) * (y1 - y0) < 12: continue
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='#20242a', lw=0.45, alpha=0.45))


def colorbar(fig, im, label):
    cax = fig.add_axes([0.92, 0.07, 0.014, 0.80])
    cb = fig.colorbar(im, cax=cax); cb.outline.set_edgecolor(GRID)
    cb.ax.tick_params(colors=MUTED, labelsize=8); cb.set_label(label, color=INK, fontsize=9)
    return cb


def label(ax, x, y, text, dx=6, dy=-6):
    ax.annotate(text, (x, y), xytext=(x + dx, y + dy), fontsize=8.5, color=INK, ha='left', va='center',
                arrowprops=dict(arrowstyle='-', color=INK, lw=0.7), bbox=dict(boxstyle='round,pad=0.25', fc='white', ec=GRID, lw=0.6))


def main():
    cfg = json.load(open(sys.argv[1])); here = os.path.dirname(os.path.abspath(sys.argv[1]))
    path = os.path.normpath(os.path.join(here, cfg['board'])); out = os.path.normpath(os.path.join(here, cfg['out'])); os.makedirs(out, exist_ok=True)
    name = cfg['name']
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    e = b.GetBoardEdgesBoundingBox(); cell = cfg.get('cell_mm', 0.5)
    R = Raster((mm(e.GetX()) - 2, mm(e.GetY()) - 2, mm(e.GetRight()) + 2, mm(e.GetBottom()) + 2), cell)
    inside = board_mask(b, R)
    stack = cfg['stack']; layers = list(stack)
    cu = copper_layers(b, R, layers)
    print('%s: %d x %d cells of %.2f mm, %d layers; copper cover %s' % (name, R.nx, R.ny, cell, len(layers), ', '.join('%s %.0f%%' % (l, 100 * cu[l][inside].mean()) for l in layers)))
    amb = cfg['air']['ambient_c']
    extra = {}; dc = None
    if 'dc' in cfg:
        dc = dc_solve(b, R, cfg, stack, inside)
        extra[cfg['dc']['layer']] = dc['P']
        vdrop = (cfg['dc']['volt'] - dc['V']) * 1e3
        print('dc: %.2f A from the source, copper heat %.0f mW, worst drop %.0f mV' % (dc['total'], 1e3 * np.nansum(dc['P']), np.nanmax(vdrop)))
        for ref, amp, w in dc['lumped']: print('   %-5s %.2f A  %.0f mW' % (ref, amp, 1e3 * w))
        for ref, amp, w in dc['lumped']:
            if ref in cfg.get('dc_heat_parts', []): cfg['parts'][ref] = cfg['parts'].get(ref, 0) + w
    T, parts, q_in, q_out = thermal_solve(b, R, cfg, stack, cu, inside, extra)
    top = T[0]
    print('heat in %.2f W, heat out through the faces %.2f W, hottest point %.1f C above ambient' % (q_in, q_out, np.nanmax(T)))
    rows = []
    for ref, w, k, (i0, j0, i1, j1), val in parts:
        blk = T[k][j0:j1 + 1, i0:i1 + 1]
        rows.append((float(np.nanmax(blk)), ref, w, val, (R.x0 + (i0 + i1 + 1) / 2 * cell, R.y0 + (j0 + j1 + 1) / 2 * cell)))
    rows.sort(reverse=True)
    for t, ref, w, val, _ in rows: print('   %-5s %-16s %5.2f W  board under it +%.1f C (%.0f C at %.0f C ambient)' % (ref, val[:16], w, t, t + amb, amb))
    ext = [R.x0, R.x1, R.y1, R.y0]
    # 1. temperature rise, top face
    fig, ax = base_axes(R, '%s: how hot the board gets' % name,
                        'Temperature rise of the top copper above the surrounding air (%.0f C), in still air. Total heat %.2f W. Estimated part powers; model is good to about +/-25%%.' % (amb, q_in), inside)
    im = ax.imshow(top, extent=ext, cmap=HEAT, vmin=0, vmax=max(1.0, float(np.nanmax(top))), interpolation='bilinear')
    lv = [v for v in (1, 2, 5, 10, 20, 30, 40) if v < np.nanmax(top) * 0.95]
    if lv:
        X = R.x0 + (np.arange(R.nx) + 0.5) * cell; Y = R.y0 + (np.arange(R.ny) + 0.5) * cell
        cs = ax.contour(X, Y, np.nan_to_num(top), levels=lv, colors='#20242a', linewidths=0.5, alpha=0.55)
        ax.clabel(cs, fmt='+%g C', fontsize=7, colors=INK)
    outlines(b, ax)
    used = []
    for t, ref, w, val, (x, y) in rows[:cfg.get('labels', 6)]:
        dy = -9 if y - R.y0 > 14 else 9
        while any(abs(x - ux) < 34 and abs(y + dy - uy) < 5 for ux, uy in used): dy += 5 if dy > 0 else -5
        used.append((x, y + dy)); label(ax, x, y, '%s  %s   %.2f W   +%.0f C' % (ref, val[:14], w, t), 7, dy)
    colorbar(fig, im, 'temperature rise above ambient, C')
    fig.savefig(os.path.join(out, '%s_temperature.png' % name.lower()), facecolor='white'); plt.close(fig)
    # 2. per-layer spread: small multiples, one scale
    fig, axs = plt.subplots(1, len(layers), figsize=(4.4 * len(layers), 4.4 * (R.y1 - R.y0) / (R.x1 - R.x0) + 1.3), dpi=140)
    vmax = float(np.nanmax(T))
    for k, ly in enumerate(layers):
        a = axs[k]; im = a.imshow(T[k], extent=ext, cmap=HEAT, vmin=0, vmax=vmax, interpolation='bilinear')
        a.set_title('%s   peak +%.0f C, copper %.0f%%' % (ly, np.nanmax(T[k]), 100 * cu[ly][inside].mean()), fontsize=9.5, color=INK, loc='left')
        a.set_xticks([]); a.set_yticks([])
        for s in a.spines.values(): s.set_color(GRID)
    fig.suptitle('%s: the same heat on every copper layer (one colour scale)' % name, fontsize=13, fontweight='bold', color=INK, x=0.012, ha='left')
    cb = fig.colorbar(im, ax=list(axs), fraction=0.012, pad=0.01); cb.outline.set_edgecolor(GRID); cb.ax.tick_params(colors=MUTED, labelsize=8); cb.set_label('rise above ambient, C', fontsize=9, color=INK)
    fig.savefig(os.path.join(out, '%s_temperature_layers.png' % name.lower()), facecolor='white', bbox_inches='tight'); plt.close(fig)
    if dc:
        vd = (cfg['dc']['volt'] - dc['V']) * 1e3
        fig, ax = base_axes(R, '%s: supply voltage lost in the copper' % name,
                            'Drop from the input connector along the supply copper at the assumed loads (%.1f A in total). Lumped parts (fuse, shunts) are included.' % dc['total'], inside)
        ax.imshow(np.where(inside, 0.0, np.nan), extent=ext, cmap=LinearSegmentedColormap.from_list('bg', ['#f4f5f7', '#f4f5f7']))
        im = ax.imshow(vd, extent=ext, cmap=COOL, vmin=0, vmax=float(np.nanmax(vd)), interpolation='nearest')
        outlines(b, ax)
        for n_ld, ld in enumerate(cfg['dc']['loads']):
            cells = pad_cells(b, R, ld['ref'], set(cfg['dc']['nets']), ld.get('pads'))
            i, j = cells[0][0], cells[0][1]; x = R.x0 + (i + 0.5) * cell; y = R.y0 + (j + 0.5) * cell
            v = np.nanmean([vd[min(R.ny - 1, max(0, c[1])), min(R.nx - 1, max(0, c[0]))] for c in cells if not np.isnan(vd[c[1], c[0]])] or [np.nan])
            label(ax, x, y, '%s: %.2g A, -%.0f mV' % (ld.get('name', ld['ref']), ld['amp'], v), -6 if x > R.x1 - 40 else 4, 10 + 7 * (n_ld % 2))
        colorbar(fig, im, 'voltage drop from the input, mV')
        fig.savefig(os.path.join(out, '%s_voltage_drop.png' % name.lower()), facecolor='white'); plt.close(fig)
        fig, ax = base_axes(R, '%s: how hard the supply copper is working' % name,
                            'Current per millimetre of copper width. Narrow necks light up; about 1 A/mm is comfortable on 35 um copper, several A/mm runs warm.', inside)
        ax.imshow(np.where(inside, 0.0, np.nan), extent=ext, cmap=LinearSegmentedColormap.from_list('bg', ['#f4f5f7', '#f4f5f7']))
        Jm = np.where(dc['J'] > 1e-3, dc['J'], np.nan)
        im = ax.imshow(Jm, extent=ext, cmap=HEAT, norm=LogNorm(vmin=0.01, vmax=max(1.0, float(np.nanmax(Jm)))), interpolation='nearest')
        outlines(b, ax)
        jj = np.nan_to_num(Jm); j, i = np.unravel_index(np.argmax(jj), jj.shape)
        label(ax, R.x0 + (i + 0.5) * cell, R.y0 + (j + 0.5) * cell, 'peak %.1f A/mm' % jj[j, i], 8, -10)
        colorbar(fig, im, 'current density, A per mm of width (log scale)')
        fig.savefig(os.path.join(out, '%s_current_density.png' % name.lower()), facecolor='white'); plt.close(fig)
    xt_rows = []; xt = None
    if 'crosstalk' in cfg:
        xt, pairs = crosstalk(b, R, cfg, layers)
        best = sorted(pairs.items(), key=lambda kv: -kv[1][0])
        seen = set()
        for (a_, b_, ly), (sc, ln, gp) in best:
            if (b_, a_, ly) in seen: continue
            seen.add((a_, b_, ly)); xt_rows.append((a_.split('/')[-1], b_.split('/')[-1], ly, sc, ln, gp))
        print('crosstalk: strongest neighbours (score = mm run together, weighted by coupling):')
        for a_, b_, ly, sc, ln, gp in xt_rows[:12]: print('   %-16s <-> %-16s %-6s score %5.1f  runs together %5.1f mm  gap %.2f mm' % (a_, b_, ly, sc, ln, gp))
        show = [l for l in layers if np.nansum(xt[l]) > 0]
        fig, axs = plt.subplots(len(show), 1, figsize=(13.5, (13.5 * (R.y1 - R.y0) / (R.x1 - R.x0)) * len(show) + 1.4), dpi=120, squeeze=False)
        for k_, ly in enumerate(show):
            a = axs[k_][0]
            a.imshow(np.where(inside, 0.0, np.nan), extent=ext, cmap=LinearSegmentedColormap.from_list('bg', ['#f4f5f7', '#f4f5f7']))
            im = a.imshow(xt[ly], extent=ext, cmap=VIOLET, vmin=0, vmax=1, interpolation='nearest')
            a.set_title('%s' % ly, fontsize=10, color=INK, loc='left'); a.tick_params(colors=MUTED, labelsize=8)
            for sp_ in a.spines.values(): sp_.set_color(GRID)
        fig.suptitle('%s: where signal tracks run close enough to talk to each other' % name, fontsize=14, fontweight='bold', color=INK, x=0.06, ha='left', y=0.995)
        cb = fig.colorbar(im, ax=[r_[0] for r_ in axs], fraction=0.018, pad=0.012); cb.outline.set_edgecolor(GRID); cb.ax.tick_params(colors=MUTED, labelsize=8)
        cb.set_label('coupling to the nearest other signal, scaled by how fast that signal switches (0 to 1)', fontsize=9, color=INK)
        fig.savefig(os.path.join(out, '%s_crosstalk.png' % name.lower()), facecolor='white', bbox_inches='tight'); plt.close(fig)
    # 3d viewer: 8 bit grids per layer and mode, coloured in the browser
    fineR = Raster((R.x0, R.y0, R.x1, R.y1), cell / 2)
    cu2 = copper_layers(b, fineR, layers)
    def down(a, f):
        ny_, nx_ = a.shape[0] // f * f, a.shape[1] // f * f
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore'); return np.nanmax(a[:ny_, :nx_].reshape(ny_ // f, f, nx_ // f, f), axis=(1, 3))
    tmax = float(np.nanmax(T))
    modes = [{'id': 'heat', 'label': 'Heat', 'unit': 'C above ambient', 'min': 0, 'max': round(tmax, 1), 'log': False, 'ramp': 'heat',
              'grids': [png_b64(q8(T[k_], 0, tmax)) for k_ in range(len(layers))]}]
    notes = {'heat': 'How much warmer than the surrounding air each layer runs. Heat starts under the parts, spreads sideways through copper and leaves through both faces.'}
    if dc:
        vd = (cfg['dc']['volt'] - dc['V']) * 1e3; jm = np.where(dc['J'] > 1e-3, dc['J'], np.nan)
        blank = png_b64(np.zeros((R.ny, R.nx), np.uint8)); li = layers.index(cfg['dc']['layer'])
        modes.append({'id': 'current', 'label': 'Current', 'unit': 'A per mm of copper width', 'min': 0.01, 'max': round(float(np.nanmax(jm)), 2), 'log': True, 'ramp': 'heat',
                      'grids': [png_b64(q8(jm, 0.01, float(np.nanmax(jm)), True)) if k_ == li else blank for k_ in range(len(layers))]})
        modes.append({'id': 'drop', 'label': 'Voltage drop', 'unit': 'mV lost from the input', 'min': 0, 'max': round(float(np.nanmax(vd)), 0), 'log': False, 'ramp': 'cool',
                      'grids': [png_b64(q8(vd, 0, float(np.nanmax(vd)))) if k_ == li else blank for k_ in range(len(layers))]})
        notes['current'] = 'How hard the supply copper works: amps squeezed through each millimetre of copper width. Narrow necks glow.'
        notes['drop'] = 'Voltage already lost in copper, fuse and shunts by the time the supply reaches each point.'
    if xt:
        modes.append({'id': 'xtalk', 'label': 'Crosstalk', 'unit': 'coupling to the nearest other signal, scaled by its speed (0 to 1)', 'min': 0, 'max': 1, 'log': False, 'ramp': 'violet',
                      'grids': [png_b64(q8(down(xt[l], SS // 2), 0, 1)) for l in layers]})
        notes['xtalk'] = 'Crosstalk is one signal leaking into its neighbour. Tracks glow where a fast-switching signal runs close beside them compared with their height over the ground plane. Slow and static neighbours are dimmed.'
    write_viewer(os.path.join(out, '%s_viewer.html' % name.lower()), name, R, layers, [(np.clip(cu2[l], 0, 1) * 255).astype(np.uint8) for l in layers], modes, notes)
    json.dump({'name': name, 'ambient_c': amb, 'heat_w': round(float(q_in), 3), 'peak_rise_c': round(float(np.nanmax(T)), 2),
               'parts': [{'ref': r_, 'value': v_, 'watt': round(w_, 3), 'rise_c': round(t_, 2)} for t_, r_, w_, v_, _ in rows]},
              open(os.path.join(out, '%s_thermal.json' % name.lower()), 'w'), indent=1)
    print('wrote pictures to', out)


if __name__ == '__main__':
    main()
