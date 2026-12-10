import json
import math
import os
import re
import sys

import pcbnew

import rlib

# planned escapes for the fmc data / control balls of the stm32 (U11) and fpga (U100), for hand routing of
# the bundles in between. inner layers have no ball pads, so the ball lines are the channels between the
# dogbone vias: each via takes a half-cell 45 degree hop onto a ball line and runs straight out along it to
# just past the package edge. one net per (package, side, layer, line); innermost vias are planned first
# since they have the fewest options. 0.1 mm tracks (bga escape rule). nets in SKIP (already being routed
# by hand) and every existing track are left alone; nothing but the new escape copper is added.
# usage: escfmc.py <board 10.0> <report.json>       (edits the board in place)
PCB, REPORT = sys.argv[1:3]
SKIP = set(os.environ.get('SKIP', 'FMC_NBL0 FMC_NBL1 FMC_NBL2 FMC_NBL3').split())
W = 0.1
CLR = 0.127         # outside the bga; the courtyards themselves get 0.09 (BGA_RECTS)
OUT = -0.1          # escape ends just inside the courtyard (all of it is bga escape copper)
bd = rlib.Board(PCB)
b = bd.b
MM = 1e6
rlib.TIGHT = True


def court(ref):
    c = b.FindFootprintByReference(ref).GetCourtyard(pcbnew.F_CrtYd).BBox()
    return (c.GetLeft() / MM, c.GetTop() / MM, c.GetRight() / MM, c.GetBottom() / MM)


PKG = {'U11': dict(pitch=0.8, box=court('U11')), 'U100': dict(pitch=1.0, box=court('U100'))}
for ref, p in PKG.items():
    rlib.BGA_RECTS.append(p["box"] + (0.09,))


def layer_of(net):
    return 'In2.Cu' if re.match(r'FMC_D(\d|1[0-5])$', net) else 'In5.Cu'


# stm32 side per net: west half goes west (towards the fpga); the east half wraps round the nearer of
# north / south, so it escapes on that edge
u11 = b.FindFootprintByReference('U11')
ux, uy = u11.GetPosition().x / MM, u11.GetPosition().y / MM


def sides(ref, x, y):
    x0, y0, x1, y1 = PKG[ref]['box']
    if ref == 'U11':
        if x < ux - 0.5:
            s = ['W', 'N' if y < uy else 'S']
        else:
            s = ['N', 'E'] if y < uy else ['S', 'E']
        return s
    d = {'E': x1 - x, 'S': y1 - y, 'N': y - y0}
    return sorted(['E', 'S', 'N'], key=lambda k: d[k] + (0 if k == 'E' else 3.0))[:2]


jobs = []
for ref in PKG:
    f = b.FindFootprintByReference(ref)
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        n = p.GetNetname()
        if not re.match(r'FMC_(D\d|N|CLK)', n) or n in SKIP:
            continue
        x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
        vs = [v for v in bd.vias if v[3] == n and math.hypot(v[0] - x, v[1] - y) < 0.95]
        if not vs:
            jobs.append((ref, n, (x, y), None))
            continue
        v = min(vs, key=lambda v: math.hypot(v[0] - x, v[1] - y))
        jobs.append((ref, n, (x, y), (v[0], v[1])))


def depth(ref, v):
    x0, y0, x1, y1 = PKG[ref]['box']
    return min(v[0] - x0, x1 - v[0], v[1] - y0, y1 - v[1])


def candidates(ref, n, v, fcu=False):
    h = PKG[ref]['pitch'] / 2
    x0, y0, x1, y1 = PKG[ref]['box']
    pref = layer_of(n)
    alt = 'In5.Cu' if pref == 'In2.Cu' else 'In2.Cu'
    lays = ('F.Cu',) if fcu else (pref, alt, 'B.Cu')
    ks = (0, 1) if fcu else (1, 3, 5)
    out = []
    for si, s in enumerate(sides(ref, *v)):
        for li, ly in enumerate(lays):
            for k in ks:
                for sg in ((-1, 1) if k else (0,)):
                    if s in 'EW':
                        dx = 1 if s == 'E' else -1
                        hop = (v[0] + dx * k * h, v[1] + sg * k * h)
                        end = (x1 + OUT if s == 'E' else x0 - OUT, hop[1])
                    else:
                        dy = 1 if s == 'S' else -1
                        hop = (v[0] + sg * k * h, v[1] + dy * k * h)
                        end = (hop[0], y1 + OUT if s == 'S' else y0 - OUT)
                    L = math.hypot(end[0] - hop[0], end[1] - hop[1])
                    pts = [v, end] if k == 0 else [v, hop, end]
                    out.append((si * 100 + li * 40 + k * 3 + L, s, ly, pts))
    out.sort(key=lambda c: c[0])
    return out


def clear(ly, pts, n, start=0.22):
    xs_ = [q[0] for q in pts]
    ys_ = [q[1] for q in pts]
    win = (min(xs_) - 0.6, min(ys_) - 0.6, max(xs_) + 0.6, max(ys_) + 0.6)
    blocked, xs, ys = bd.grid(ly, win, W / 2, {n}, CLR, margin=0.01)
    # the via cell itself is the net's own copper: start the check just outside it
    a, z = pts[0], pts[1]
    d = math.hypot(z[0] - a[0], z[1] - a[1])
    st = (a[0] + (z[0] - a[0]) * start / d, a[1] + (z[1] - a[1]) * start / d)
    segs = [(st, pts[1])] + list(zip(pts[1:], pts[2:]))
    return all(rlib.seg_clear(blocked, xs[0], ys[0], p, q) for p, q in segs)


done, fail = [], []
# balls without a dogbone: straight out (or one half-cell hop) on F.Cu from the ball itself
for ref, n, ball, v in jobs:
    if v is not None:
        continue
    for cost, s, ly, pts in candidates(ref, n, ball, fcu=True):
        if clear(ly, pts, n, start=0.3):
            st = []
            bd.stage_track(pts, W, n, ly, st)
            bd.commit(st)
            done.append(dict(ref=ref, net=n, side=s, layer=ly, end=pts[-1], pref=False, length=rlib.length(pts)))
            break
    else:
        fail.append(dict(ref=ref, net=n, why='no dogbone via and no f.cu way out', ball=ball))
order = sorted([j for j in jobs if j[3]], key=lambda j: -depth(j[0], j[3]))
for ref, n, ball, v in order:
    for cost, s, ly, pts in candidates(ref, n, v):
        if clear(ly, pts, n):
            st = []
            bd.stage_track(pts, W, n, ly, st)
            bd.commit(st)
            done.append(dict(ref=ref, net=n, side=s, layer=ly, end=pts[-1], pref=ly == layer_of(n), length=rlib.length(pts)))
            break
    else:
        fail.append(dict(ref=ref, net=n, why='no free channel', via=v))
# second pass: whatever the straight channels could not take gets a routed escape (shortest path round the
# obstacles) to the nearest free point just outside the edge, on its planned layer first
def edge_targets(ref, s, q, pitch):
    x0, y0, x1, y1 = PKG[ref]['box']
    out = []
    for k in range(-12, 13):
        if s in 'EW':
            y = round((q[1] + k * pitch / 2) / (pitch / 2)) * (pitch / 2)
            if y0 - 3 < y < y1 + 3:
                out.append((abs(k), (x1 + OUT if s == 'E' else x0 - OUT, y)))
        else:
            x = round((q[0] + k * pitch / 2) / (pitch / 2)) * (pitch / 2)
            if x0 - 3 < x < x1 + 3:
                out.append((abs(k), (x, y1 + OUT if s == 'S' else y0 - OUT)))
    out.sort()
    return [p for _, p in out]


retry, fail = fail, []
for d in retry:
    ref, n = d['ref'], d['net']
    start = d.get('via') or d.get('ball')
    via = d.get('via') is not None
    pref = layer_of(n)
    lays = (pref, 'In5.Cu' if pref == 'In2.Cu' else 'In2.Cu', 'B.Cu') if via else ('F.Cu',)
    got = None
    for s in sides(ref, *start):
        for ly in lays:
            for tg in edge_targets(ref, s, start, PKG[ref]['pitch'])[:10]:
                pts = bd.path(ly, start, tg, W / 2, {n}, CLR, margin=2.0, half_in=W / 2)
                bx0, by0, bx1, by1 = PKG[ref]['box']
                if pts and not all(bx0 + 0.02 < q[0] < bx1 - 0.02 and by0 + 0.02 < q[1] < by1 - 0.02 for q in pts):
                    pts = None
                if pts:
                    got = (s, ly, pts)
                    break
            if got:
                break
        if got:
            break
    if got:
        s, ly, pts = got
        st = []
        bd.stage_track(pts, W, n, ly, st)
        bd.commit(st)
        done.append(dict(ref=ref, net=n, side=s, layer=ly, end=pts[-1], pref=ly == pref, length=rlib.length(pts), routed=True))
    else:
        fail.append(d)
bd.save()
json.dump(dict(done=done, fail=fail), open(REPORT, 'w'), indent=1)
for ref in PKG:
    d = [x for x in done if x['ref'] == ref]
    print('%s: escaped %d (%d on the planned layer, %d routed round obstacles); sides %s' % (ref, len(d), sum(x['pref'] for x in d), sum(1 for x in d if x.get('routed')),
          {s: sum(1 for x in d if x['side'] == s) for s in 'NSEW' if any(x['side'] == s for x in d)}))
for x in fail:
    print('  not escaped: %s %s (%s)' % (x['ref'], x['net'], x['why']))
