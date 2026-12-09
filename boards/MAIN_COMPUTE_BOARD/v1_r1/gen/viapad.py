import json
import math
import sys

import numpy as np
import pcbnew

import pslib

# via-in-pad decoupling under a bga: each named 0402 cap is placed on an adjacent pair of its own nets'
# vias (power via + ground via, one ball pitch apart in a row or column), one pad centred on each, so the
# cap needs no stubs or new vias (the vias are resin filled and capped at fab: via-in-pad / POFV option).
# the pair nearest the cap's current spot wins, provided both pads and the courtyard clear every other
# net's copper and other parts; each via pair is used once. the cap's old stitching (stubs from its pads
# and vias nothing else uses) is removed only if it moves. writes a json of what changed (for porting to
# another file format). usage: viapad.py <board> <changes.json> REF [REF ...]
PCB, OUT, REFS = sys.argv[1], sys.argv[2], sys.argv[3:]
MM = 1e6
GAP = 0.10
b = pcbnew.LoadBoard(PCB)
pl = pslib.Placer(b)
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
GRAVE = []
changes = {'moved': {}, 'removed': [], 'added': []}


def copper():
    ts = b.Tracks()
    vias, segs = [], []
    for i in range(len(ts)):
        q = ts[i]
        if q.GetClass() == 'PCB_VIA':
            vias.append((q.GetPosition().x / MM, q.GetPosition().y / MM, q.Cast().GetWidth(pcbnew.F_Cu) / 2 / MM, q.GetNetname(), q))
        elif q.GetLayer() == pcbnew.B_Cu:
            segs.append((q.GetStart().x / MM, q.GetStart().y / MM, q.GetEnd().x / MM, q.GetEnd().y / MM, q.GetWidth() / 2 / MM, q.GetNetname(), q))
    return vias, segs


def pads_b(skip):
    out = []
    for f in b.Footprints():
        if f.GetReference() == skip:
            continue
        for p in f.Pads():
            if p.IsOnLayer(pcbnew.B_Cu):
                bb = p.GetBoundingBox()
                out.append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, p.GetNetname()))
    return out


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - x1 - u * dx, py - y1 - u * dy)


def pad_clear(p, vias, segs, opads):
    px, py, n = p.GetPosition().x / MM, p.GetPosition().y / MM, p.GetNetname()
    bb = p.GetBoundingBox()
    hx, hy = bb.GetWidth() / MM / 2, bb.GetHeight() / MM / 2
    for vx, vy, vr, vn, _ in vias:
        if vn != n and max(abs(vx - px) - hx, 0) ** 2 + max(abs(vy - py) - hy, 0) ** 2 < (vr + GAP) ** 2:
            return False
    for x1, y1, x2, y2, hw, sn, _ in segs:
        if sn != n and min(x1, x2) - hw - GAP < px + hx and max(x1, x2) + hw + GAP > px - hx and \
                min(y1, y2) - hw - GAP < py + hy and max(y1, y2) + hw + GAP > py - hy:
            # sample the pad outline against the segment
            for sx, sy in ((px - hx, py - hy), (px + hx, py - hy), (px - hx, py + hy), (px + hx, py + hy), (px, py)):
                if seg_dist(sx, sy, x1, y1, x2, y2) < hw + GAP:
                    return False
    for l, t, r, bt, on in opads:
        if on != n and l - GAP < px + hx and r + GAP > px - hx and t - GAP < py + hy and bt + GAP > py - hy:
            return False
    return True


# park every cap we may move (PARK env, plus the ones being placed) away from the via field first, so they
# do not block each other's via pairs; the ones not placed go back to where they were
import os
park_refs = sorted(set(REFS) | set(os.environ.get('PARK', '').split()))
home = {}
for k_, r_ in enumerate(park_refs):
    f_ = pl.fps.get(r_)
    if f_ is None:
        continue
    home[r_] = (f_.GetPosition(), f_.GetOrientationDegrees())
    f_.SetPosition(V(20 + 3 * (k_ % 10), 20 + 3 * (k_ // 10)))
vias, segs = copper()
used = set()
report = []
for ref in REFS:
    f = pl.fps.get(ref)
    if f is None or not f.IsFlipped():
        continue
    nets = [f.Pads()[k].GetNetname() for k in range(len(f.Pads()))]
    gnd = [n for n in nets if n.startswith('GND')]
    pwr = [n for n in nets if not n.startswith('GND')]
    if len(gnd) != 1 or len(pwr) != 1:
        report.append('%s: not a power/ground cap, skipped' % ref)
        continue
    pn, gn = pwr[0], gnd[0]
    x0, y0, r0 = home[ref][0].x / MM, home[ref][0].y / MM, home[ref][1]
    pv = [v for v in vias if v[3] == pn]
    gv = [v for v in vias if v[3] == gn]
    cands = []
    for a in pv:
        for g in gv:
            d = math.hypot(a[0] - g[0], a[1] - g[1])
            if 0.94 <= d <= 1.02 and (abs(a[0] - g[0]) < 0.02 or abs(a[1] - g[1]) < 0.02) and (id(a[4]), id(g[4])) not in used:
                cands.append((math.hypot((a[0] + g[0]) / 2 - x0, (a[1] + g[1]) / 2 - y0), a, g))
    if os.environ.get('SITES'):
        S = json.load(open(os.environ['SITES']))
        keep = []
        for c in cands:
            mx, my = (c[1][0] + c[2][0]) / 2, (c[1][1] + c[2][1]) / 2
            if any(abs(mx - s[0]) < 0.05 and abs(my - s[1]) < 0.05 for s in S):
                keep.append(c)
        cands = keep
    cands.sort(key=lambda c: c[0])
    opads = pads_b(ref)
    placed = None
    for dist, a, g in cands[:60]:
        cx, cy = (a[0] + g[0]) / 2, (a[1] + g[1]) / 2
        horiz = abs(a[1] - g[1]) < 0.02
        for rot in ((0, 180) if horiz else (90, 270)):
            f.SetOrientationDegrees(rot)
            f.SetPosition(V(cx, cy))
            # the power pad must land on the power via
            ok_side = all(
                math.hypot(f.Pads()[k].GetPosition().x / MM - (a[0] if f.Pads()[k].GetNetname() == pn else g[0]),
                           f.Pads()[k].GetPosition().y / MM - (a[1] if f.Pads()[k].GetNetname() == pn else g[1])) < 0.1
                for k in range(len(f.Pads())))
            if not ok_side:
                continue
            if all(pad_clear(f.Pads()[k], vias, segs, opads) for k in range(len(f.Pads()))) and pl.ok(f, gap=0.05):
                placed = (cx, cy, rot, a, g, dist)
                break
        if placed:
            break
    if not placed:
        f.SetPosition(V(x0, y0))
        f.SetOrientationDegrees(r0)
        report.append('%s: no free via pair (%d candidates), left in place' % (ref, len(cands)))
        continue
    cx, cy, rot, a, g, dist = placed
    used.add((id(a[4]), id(g[4])))
    # old stitching: B.Cu stubs from the cap's old pads, and their far-end vias if nothing else uses them
    oldpads = []
    f.SetPosition(V(x0, y0))
    f.SetOrientationDegrees(r0)
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        oldpads.append((p.GetBoundingBox(), p.GetNetname()))
    f.SetPosition(V(cx, cy))
    f.SetOrientationDegrees(rot)
    kill = []
    for x1, y1, x2, y2, hw, sn, q in segs:
        for bb, n in oldpads:
            if sn == n and (bb.Contains(q.GetStart()) or bb.Contains(q.GetEnd())):
                kill.append(q)
                for e in (q.GetStart(), q.GetEnd()):
                    if bb.Contains(e):
                        continue
                    for vx, vy, vr, vn, v in vias:
                        if vn == n and v not in (a[4], g[4]) and math.hypot(vx - e.x / MM, vy - e.y / MM) < 0.02:
                            others = [s for s in segs if s[5] == n and s[6] is not q and
                                      (math.hypot(s[0] - vx, s[1] - vy) < 0.02 or math.hypot(s[2] - vx, s[3] - vy) < 0.02)]
                            if not others:
                                kill.append(v)
    kill = list({id(q): q for q in kill}.values())
    for q in kill:
        changes['removed'].append(q.m_Uuid.AsString())
        b.Remove(q)
    GRAVE.extend(kill)
    changes['moved'][f.m_Uuid.AsString()] = {'ref': ref, 'x': round(cx, 6), 'y': round(cy, 6), 'rot': rot}
    vias, segs = copper()
    report.append('%s: on %s / %s vias at (%.2f, %.2f), moved %.1f mm, removed %d old stitching items' % (ref, pn, gn, cx, cy, dist, len(kill)))
    print(report[-1], flush=True)
for r_, (pos_, rot_) in home.items():
    if pl.fps[r_].m_Uuid.AsString() not in changes['moved']:
        pl.fps[r_].SetPosition(pos_)
        pl.fps[r_].SetOrientationDegrees(rot_)
b.Save(PCB)
json.dump(changes, open(OUT, 'w'), indent=1)
print('\n'.join(r for r in report if 'left in place' in r or 'skipped' in r))
print('placed %d of %d' % (len(changes['moved']), len(REFS)))
