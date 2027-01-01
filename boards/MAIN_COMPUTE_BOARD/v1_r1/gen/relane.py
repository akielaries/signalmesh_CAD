import collections
import json
import math
import os
import re
import sys

import numpy as np
import pcbnew

# relane.py <in> <out> <x0> <y0> <x1> <y1> <bans.json> <changes.json> [layers]
# re-lay the part of each signal track that crosses the window left to right as a lane with the fewest
# 45 degree jogs: per net, a column-by-column search (moves east, north-east, south-east on a 0.025 mm
# grid) against everything else on the layer, at one width. a net is changed only when the new lane has
# fewer bends, or the same bends and is shorter. vias, pads and junctions are never moved.
# env RELANE_ESC: x positions xa,xb; left of xa and right of xb the escape-area width and clearance apply
# (RELANE_EW 0.1, RELANE_ECLR 0.095) and the lane is necked exactly at those lines
# env RELANE_W: lane width mm (0.127), RELANE_CLR: clearance mm (0.14), RELANE_BEND: cost of a bend in mm (2.0),
# RELANE_SKIP: comma list of nets, RELANE_KEEP: dumpk rows that must stay
SRC, DST = sys.argv[1:3]
X0, Y0, X1, Y1 = [float(v) for v in sys.argv[3:7]]
bans = json.load(open(sys.argv[7])) if os.path.exists(sys.argv[7]) else []
CH = sys.argv[8]
LAYERS = sys.argv[9].split(',') if len(sys.argv) > 9 else ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu']
W = float(os.environ.get('RELANE_W', '0.127'))
CLR = float(os.environ.get('RELANE_CLR', '0.14'))
BEND = float(os.environ.get('RELANE_BEND', '2.0'))
SKIP = set(os.environ.get('RELANE_SKIP', '').split(','))
ESC = [float(v) for v in os.environ['RELANE_ESC'].split(',')] if os.environ.get('RELANE_ESC') else [-1e9, 1e9]
EW = float(os.environ.get('RELANE_EW', '0.1'))
ECLR = float(os.environ.get('RELANE_ECLR', '0.095'))
width_at = lambda x: W if ESC[0] <= x <= ESC[1] else EW
MM = 1e6
P = 0.025
MARG = 2.5
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
b = pcbnew.LoadBoard(SRC)
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+'), ('H', 'L'), ('L', 'H')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


KEEP = collections.defaultdict(list)
if os.environ.get('RELANE_KEEP'):
    for k in json.load(open(os.environ['RELANE_KEEP'])):
        if k[0] == 'PCB_TRACK':
            KEEP[b.GetLayerName(k[2])].append(((k[3] + k[5]) / 2 / MM, (k[4] + k[6]) / 2 / MM))
# everything is read once, before any removal
SEG = []      # [net, layer name, ax, ay, bx, by, half width, object, alive, int ends]
VIA = []
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        VIA.append((n, t.GetPosition().x / MM, t.GetPosition().y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, (t.GetPosition().x, t.GetPosition().y)))
    elif t.GetClass() == 'PCB_TRACK':
        SEG.append([n, t.GetLayerName(), t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM, t.GetWidth() / MM / 2, t, True,
                    (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetNet()])
PADS = []
padpts = collections.defaultdict(set)
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        c = p.GetPosition()
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        padpts[sh(p.GetNetname())].add((c.x, c.y))
        lays = set(LAYERS) | {'F.Cu', 'B.Cu'} if tht else {'B.Cu' if f.IsFlipped() else 'F.Cu'}
        PADS.append((sh(p.GetNetname()), lays, bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
ZN = collections.defaultdict(list)
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and (z.GetNetname() in ('GND', '') or z.GetTeardropAreaType() != 0):
        continue
    bb = z.GetBoundingBox()
    for ly in z.GetLayerSet().CuStack():
        ZN[b.GetLayerName(ly)].append((z.Outline(), bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, sh(z.GetNetname())))
viapts = collections.defaultdict(set)
for v in VIA:
    viapts[v[0]].add(v[4])
DIRV = {0: (1, 0), 1: (1, 1), 2: (1, -1)}


def dir_of(ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx <= 1e-6:
        return None
    if abs(dy) < 1e-6:
        return 0
    if abs(abs(dy) - dx) < 1e-4:
        return 1 if dy > 0 else 2
    return None


def lane(n, ly, p, q, din, dout, own):
    ya, yb = min(p[1], q[1]) - MARG, max(p[1], q[1]) + MARG
    NX = int(round((q[0] - p[0]) / P)) + 1
    j0 = int(math.floor((ya - p[1]) / P))
    NY = int((yb - ya) / P) + 1
    cx = p[0] + np.arange(NX) * P
    cy = p[1] + (j0 + np.arange(NY)) * P
    if abs(cx[-1] - q[0]) > 0.001:
        return 'off grid'
    tj = int(round((q[1] - cy[0]) / P))
    if abs(cy[tj] - q[1]) > 0.001:
        return 'off grid'
    gx, gy = np.meshgrid(cx, cy, indexing='ij')
    blk = np.zeros((NX, NY), bool)
    mid = (cx >= ESC[0] - 0.06) & (cx <= ESC[1] + 0.06)
    blk2 = np.zeros((NX, NY), bool)
    R = W / 2 + CLR
    R2 = EW / 2 + ECLR

    def seg(ax, ay, bx, by, r):
        if max(ax, bx) + r < cx[0] or min(ax, bx) - r > cx[-1] or max(ay, by) + r < cy[0] or min(ay, by) - r > cy[-1]:
            return
        a0 = max(0, int((min(ax, bx) - r - cx[0]) / P))
        a1 = min(NX, int((max(ax, bx) + r - cx[0]) / P) + 2)
        c0 = max(0, int((min(ay, by) - r - cy[0]) / P))
        c1 = min(NY, int((max(ay, by) + r - cy[0]) / P) + 2)
        if a0 >= a1 or c0 >= c1:
            return
        sx, sy = gx[a0:a1, c0:c1], gy[a0:a1, c0:c1]
        dx, dy = bx - ax, by - ay
        d2 = dx * dx + dy * dy
        t = np.zeros_like(sx) if d2 == 0 else np.clip(((sx - ax) * dx + (sy - ay) * dy) / d2, 0, 1)
        dd = np.hypot(sx - ax - t * dx, sy - ay - t * dy)
        blk[a0:a1, c0:c1] |= dd < r
        blk2[a0:a1, c0:c1] |= dd < r - (R - R2)

    for s in SEG:
        if not s[8] or s[1] != ly or id(s) in own:
            continue
        if s[0] != n:
            seg(s[2], s[3], s[4], s[5], s[6] + R)
        else:
            # own copper outside the stretch: keep off it, except right at the two end points
            ax, ay, bx, by = s[2:6]
            ln = math.hypot(bx - ax, by - ay)
            for e in (p, q):
                if ln > 0 and math.hypot(ax - e[0], ay - e[1]) < 1e-4:
                    k = min(1.0, 0.4 / ln)
                    ax, ay = ax + (bx - ax) * k, ay + (by - ay) * k
                elif ln > 0 and math.hypot(bx - e[0], by - e[1]) < 1e-4:
                    k = min(1.0, 0.4 / ln)
                    bx, by = bx + (ax - bx) * k, by + (ay - by) * k
            if math.hypot(bx - ax, by - ay) > 1e-6:
                seg(ax, ay, bx, by, s[6] + W / 2 + 0.02)
    for v in VIA:
        # the net's own via at either end of the stretch is where the lane starts or lands
        if v[0] == n and (math.hypot(v[1] - p[0], v[2] - p[1]) < 1e-4 or math.hypot(v[1] - q[0], v[2] - q[1]) < 1e-4):
            continue
        seg(v[1], v[2], v[1], v[2], v[3] + (R if v[0] != n else W / 2 + 0.02))
    for pn, lays, l, t_, r_, bt in PADS:
        if ly not in lays or pn == n or r_ + R < cx[0] or l - R > cx[-1] or bt + R < cy[0] or t_ - R > cy[-1]:
            continue
        ddx = np.maximum(np.maximum(l - gx, gx - r_), 0)
        ddy = np.maximum(np.maximum(t_ - gy, gy - bt), 0)
        blk |= np.hypot(ddx, ddy) < R
        blk2 |= np.hypot(ddx, ddy) < R2
    for o, l, t_, r_, bt, zn in ZN.get(ly, ()):
        if zn == n or r_ < cx[0] or l > cx[-1] or bt < cy[0] or t_ > cy[-1]:
            continue
        for i in range(0, NX, 4):
            for j in range(0, NY, 4):
                if o.Contains(pcbnew.VECTOR2I(int(cx[i] * MM), int(cy[j] * MM))):
                    blk[max(0, i - 8):i + 9, max(0, j - 8):j + 9] = True
                    blk2[max(0, i - 8):i + 9, max(0, j - 8):j + 9] = True
    blk[~mid, :] = blk2[~mid, :]
    sj = -j0
    blk[0, sj] = False
    blk[NX - 1, tj] = False
    INF = 1e9
    cost = np.full((3, NY), INF)
    back = np.zeros((NX, 3, NY), np.int8)
    xc = (NX - 1) / 2
    # first step: a direction other than the incoming one costs a bend at the start vertex
    for d in range(3):
        cost[d, sj] = 0 if din is None or d == din else (BEND if (d == 0 or din == 0) else INF)
    first = cost.copy()
    hist = [first]
    step = (P, P * math.sqrt(2), P * math.sqrt(2))
    for i in range(1, NX):
        turn = BEND + 0.002 * abs(i - 1 - xc)
        new = np.full((3, NY), INF)
        prev = hist[-1]
        for d in range(3):
            dj = DIRV[d][1]
            # arriving at row j with direction d means coming from row j - dj at the previous column
            src = np.full((3, NY), INF)
            if dj == 0:
                src[:, :] = prev
            elif dj == 1:
                src[:, 1:] = prev[:, :-1]
            else:
                src[:, :-1] = prev[:, 1:]
            if i > 1:
                # the direction used for this step was chosen at the previous node: charge the turn there
                cand = src.copy()
                for d2 in range(3):
                    if d2 != d:
                        cand[d2] += turn if (d == 0 or d2 == 0) else INF
                best = cand.argmin(axis=0)
                val = cand.min(axis=0)
            else:
                best = np.full(NY, d, np.int8)
                val = src[d]
            val = val + step[d]
            val[blk[i]] = INF
            new[d] = val
            back[i, d] = best
        hist.append(new)
    fin = hist[-1][:, tj].copy()
    for d in range(3):
        if dout is not None and d != dout:
            fin[d] += BEND if (d == 0 or dout == 0) else INF
    d = int(fin.argmin())
    if fin[d] >= INF / 2:
        if os.environ.get('RELANE_DEBUG'):
            last = max(i for i in range(NX) if hist[i].min() < INF / 2)
            jj = int(hist[last].min(axis=0).argmin())
            print('DBG', n, ly, p, q, 'din', din, 'dout', dout, 'reached x', round(float(cx[last]), 3), 'y', round(float(cy[jj]), 3), 'of', NX)
        return 'blocked'
    # walk back
    pts = [(NX - 1, tj)]
    dirs = []
    i, j = NX - 1, tj
    while i > 0:
        dirs.append(d)
        pd = int(back[i, d, j]) if i > 1 else d
        j -= DIRV[d][1]
        i -= 1
        pts.append((i, j))
        d = pd
    pts.reverse()
    dirs.reverse()
    out = [p]
    for k in range(1, len(dirs)):
        if dirs[k] != dirs[k - 1]:
            out.append((float(cx[pts[k][0]]), float(cy[pts[k][1]])))
    out.append(q)
    bends = len(out) - 2 + (1 if din is not None and dirs[0] != din else 0) + (1 if dout is not None and dirs[-1] != dout else 0)
    return out, bends


changes = []
why = collections.Counter()
for ly in LAYERS:
    for rnd in range(3):
        moved = 0
        nets = sorted({s[0] for s in SEG if s[8] and s[1] == ly and max(s[2], s[4]) > X0 and min(s[2], s[4]) < X1 and max(s[3], s[5]) > Y0 and min(s[3], s[5]) < Y1})
        for n in nets:
            if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or n in SKIP:
                continue
            mine = [s for s in SEG if s[8] and s[0] == n and s[1] == ly]
            ends = collections.defaultdict(list)
            for s in mine:
                ends[s[9]].append(s)
                ends[s[10]].append(s)
            alln = [s for s in SEG if s[8] and s[0] == n]
            other = collections.Counter()
            for s in alln:
                if s[1] != ly:
                    other[s[9]] += 1
                    other[s[10]] += 1
            fixed = lambda k: len(ends[k]) != 2 or k in viapts[n] or k in padpts[n] or other[k] > 0
            used = set()
            for s0 in mine:
                if id(s0) in used:
                    continue
                # grow the unbranched chain through s0
                chain = [s0]
                pts = [s0[9], s0[10]]
                for side in (0, 1):
                    while True:
                        k = pts[0] if side == 0 else pts[-1]
                        cur = chain[0] if side == 0 else chain[-1]
                        if fixed(k):
                            break
                        nx = [u for u in ends[k] if u is not cur][0]
                        if nx in chain:
                            break
                        o = nx[10] if nx[9] == k else nx[9]
                        if side == 0:
                            chain.insert(0, nx)
                            pts.insert(0, o)
                        else:
                            chain.append(nx)
                            pts.append(o)
                for s in chain:
                    used.add(id(s))
                fp = [(x / MM, y / MM) for x, y in pts]
                if fp[0][0] > fp[-1][0]:
                    fp.reverse()
                    pts = pts[::-1]
                    chain = chain[::-1]
                inside = [i for i, (x, y) in enumerate(fp) if X0 - 1e-6 <= x <= X1 + 1e-6 and Y0 <= y <= Y1]
                if len(inside) < 2:
                    continue
                a, z = inside[0], inside[-1]
                if inside != list(range(a, z + 1)) or z - a < 1 or fp[z][0] - fp[a][0] < 1.0:
                    continue
                sub = chain[a:z]
                sp = fp[a:z + 1]
                if any(math.hypot(x - bx, y - by) < 0.8 for x, y in sp for bx, by in bans):
                    why['banned'] += 1
                    continue
                if any(math.hypot((u[2] + u[4]) / 2 - kx, (u[3] + u[5]) / 2 - ky) < 0.05 for u in sub for kx, ky in KEEP[ly]):
                    why['owner copper'] += 1
                    continue
                dl = [dir_of(*sp[i], *sp[i + 1]) for i in range(len(sp) - 1)]
                obends = sum(1 for i in range(1, len(dl)) if dl[i] != dl[i - 1])
                olen = sum(math.hypot(sp[i + 1][0] - sp[i][0], sp[i + 1][1] - sp[i][1]) for i in range(len(sp) - 1))
                din = dir_of(*fp[a - 1], *fp[a]) if a > 0 else None
                dout = dir_of(*fp[z], *fp[z + 1]) if z < len(fp) - 1 else None
                if a > 0 and din is None:
                    din = -1
                if z < len(fp) - 1 and dout is None:
                    dout = -1
                obends += (1 if a > 0 and (dl[0] != din) else 0) + (1 if z < len(fp) - 1 and dl[-1] != dout else 0)
                res = lane(n, ly, sp[0], sp[-1], din if din != -1 else None, dout if dout != -1 else None, {id(u) for u in sub})
                if isinstance(res, str):
                    why[res] += 1
                    continue
                out, nb = res
                nb += (1 if din == -1 else 0) + (1 if dout == -1 else 0)
                nlen = sum(math.hypot(out[i + 1][0] - out[i][0], out[i + 1][1] - out[i][1]) for i in range(len(out) - 1))
                wide = any(abs(u[6] * 2 - width_at((u[2] + u[4]) / 2)) > 1e-6 and ESC[0] < (u[2] + u[4]) / 2 < ESC[1] for u in sub)
                if not (nb < obends or (nb == obends and (nlen < olen - 0.3 or wide))):
                    continue
                net = sub[0][11]
                for u in sub:
                    b.Remove(u[7])
                    u[8] = False
                ip = [pts[a]] + [(int(round(x * MM)), int(round(y * MM))) for x, y in out[1:-1]] + [pts[z]]
                # split where the lane crosses an escape-area line so the width changes exactly there
                sp2 = [ip[0]]
                for i in range(len(ip) - 1):
                    (ax, ay), (bx, by) = ip[i], ip[i + 1]
                    for xl in ESC:
                        xi = int(round(xl * MM))
                        if ax < xi < bx:
                            sp2.append((xi, int(round(ay + (by - ay) * (xi - ax) / (bx - ax)))))
                    sp2.append(ip[i + 1])
                ip = sp2
                for i in range(len(ip) - 1):
                    if ip[i] == ip[i + 1]:
                        continue
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(pcbnew.VECTOR2I(*ip[i]))
                    t.SetEnd(pcbnew.VECTOR2I(*ip[i + 1]))
                    wseg = width_at((ip[i][0] + ip[i + 1][0]) / 2 / MM)
                    t.SetWidth(int(round(wseg * MM)))
                    t.SetLayer(b.GetLayerID(ly))
                    t.SetNet(net)
                    b.Add(t)
                    SEG.append([n, ly, ip[i][0] / MM, ip[i][1] / MM, ip[i + 1][0] / MM, ip[i + 1][1] / MM, wseg / 2, t, True, ip[i], ip[i + 1], net])
                changes.append([n, ly, obends, nb, round(olen, 2), round(nlen, 2), sp, out])
                moved += 1
        if not moved:
            break
pcbnew.SaveBoard(DST, b)
json.dump(changes, open(CH, 'w'))
print('RELANE changed', len(changes), 'bends', sum(c[2] for c in changes), '->', sum(c[3] for c in changes), 'by layer', dict(collections.Counter(c[1] for c in changes)), 'left', dict(why))
