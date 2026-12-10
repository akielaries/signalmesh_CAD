import json
import math
import sys

import pcbnew

import rlib

# second-chance escapes for single fmc balls (after escfmc.py): for each (package, net) the ball's existing
# dogbone via and a new via on each of its four half-cell diagonals are tried; from each via a straight
# channel escape, then a routed one on any signal layer to any edge, staying inside the package outline.
# when a new via wins, the old dogbone (only copper absent from the user-owned list) is removed.
# usage: esc8.py <board 10.0> <user uuid file> <report.json> REF:NET ...    (edits the board in place)
PCB, USERF, REPORT = sys.argv[1:4]
JOBS = [a.split(':') for a in sys.argv[4:]]
W = 0.1
CLR = 0.127
MM = 1e6
user = set(open(USERF).read().split())
bd = rlib.Board(PCB)
b = bd.b
rlib.TIGHT = True


def court(ref):
    c = b.FindFootprintByReference(ref).GetCourtyard(pcbnew.F_CrtYd).BBox()
    return (c.GetLeft() / MM, c.GetTop() / MM, c.GetRight() / MM, c.GetBottom() / MM)


PKG = {'U11': dict(pitch=0.8, box=court('U11')), 'U100': dict(pitch=1.0, box=court('U100'))}
for p in PKG.values():
    rlib.BGA_RECTS.append(p['box'] + (0.09,))
SIG = ('In2.Cu', 'In5.Cu', 'B.Cu', 'F.Cu')


def free_at(ly, pts, n, half, start=0.0):
    xs_ = [q[0] for q in pts]
    ys_ = [q[1] for q in pts]
    win = (min(xs_) - 0.8, min(ys_) - 0.8, max(xs_) + 0.8, max(ys_) + 0.8)
    blocked, xs, ys = bd.grid(ly, win, half, {n}, CLR, margin=0.01)
    if len(pts) == 1:
        return rlib.seg_clear(blocked, xs[0], ys[0], pts[0], pts[0])
    a, z = pts[0], pts[1]
    d = math.hypot(z[0] - a[0], z[1] - a[1]) or 1
    st = (a[0] + (z[0] - a[0]) * start / d, a[1] + (z[1] - a[1]) * start / d)
    return all(rlib.seg_clear(blocked, xs[0], ys[0], p, q) for p, q in [(st, pts[1])] + list(zip(pts[1:], pts[2:])))


def straight(ref, v, ly):
    h = PKG[ref]['pitch'] / 2
    x0, y0, x1, y1 = PKG[ref]['box']
    out = []
    for s in 'NSEW':
        for k in (1, 3, 5):
            for sg in (-1, 1):
                if s in 'EW':
                    dx = 1 if s == 'E' else -1
                    hop = (v[0] + dx * k * h, v[1] + sg * k * h)
                    end = (x1 - 0.1 if s == 'E' else x0 + 0.1, hop[1])
                else:
                    dy = 1 if s == 'S' else -1
                    hop = (v[0] + sg * k * h, v[1] + dy * k * h)
                    end = (hop[0], y1 - 0.1 if s == 'S' else y0 + 0.1)
                out.append((math.hypot(end[0] - v[0], end[1] - v[1]), s, [v, hop, end]))
    return sorted(out)


def targets(ref, s, q):
    p = PKG[ref]['pitch']
    x0, y0, x1, y1 = PKG[ref]['box']
    out = []
    for k in range(-16, 17):
        if s in 'EW':
            y = round((q[1] + k * p / 2) / (p / 2)) * (p / 2)
            if y0 + 0.3 < y < y1 - 0.3:
                out.append((abs(k), (x1 - 0.1 if s == 'E' else x0 + 0.1, y)))
        else:
            x = round((q[0] + k * p / 2) / (p / 2)) * (p / 2)
            if x0 + 0.3 < x < x1 - 0.3:
                out.append((abs(k), (x, y1 - 0.1 if s == 'S' else y0 + 0.1)))
    return [t for _, t in sorted(out)]


def inside(ref, pts):
    x0, y0, x1, y1 = PKG[ref]['box']
    return all(x0 + 0.02 < q[0] < x1 - 0.02 and y0 + 0.02 < q[1] < y1 - 0.02 for q in pts)


def near_edge_order(ref, v):
    x0, y0, x1, y1 = PKG[ref]['box']
    d = {'E': x1 - v[0], 'W': v[0] - x0, 'S': y1 - v[1], 'N': v[1] - y0}
    return sorted(d, key=lambda k: d[k])


report = []
for ref, n in JOBS:
    f = b.FindFootprintByReference(ref)
    ball = [f.Pads()[k] for k in range(len(f.Pads())) if f.Pads()[k].GetNetname() == n][0]
    bx, by = ball.GetPosition().x / MM, ball.GetPosition().y / MM
    h = PKG[ref]['pitch'] / 2
    olds = [v for v in bd.vias if v[3] == n and math.hypot(v[0] - bx, v[1] - by) < 0.95]
    opts = [('old', (o[0], o[1])) for o in olds]
    for dx in (-1, 1):
        for dy in (-1, 1):
            q = (bx + dx * h, by + dy * h)
            if any(math.hypot(q[0] - o[0], q[1] - o[1]) < 0.05 for o in olds):
                continue
            # a new via must clear every signal layer, and its f.cu stub must clear the neighbouring pads
            if all(free_at(ly, [q], n, 0.2) for ly in SIG) and free_at('F.Cu', [(bx, by), q], n, W / 2, start=0.25):
                opts.append(('new', q))
    got = None
    if not olds:
        # a ball with no dogbone first tries straight out (or one half-cell hop) on F.Cu from the ball itself
        for L, s, pts in sorted(straight(ref, (bx, by), 'F.Cu') + [(math.hypot(e[0] - bx, e[1] - by), s_, [(bx, by), e]) for s_, e in
                                (('E', (PKG[ref]['box'][2] - 0.1, by)), ('W', (PKG[ref]['box'][0] + 0.1, by)),
                                 ('S', (bx, PKG[ref]['box'][3] - 0.1)), ('N', (bx, PKG[ref]['box'][1] + 0.1)))]):
            if (pts[1][0] - bx) ** 2 + (pts[1][1] - by) ** 2 > (3.1 * h) ** 2 and len(pts) == 3:
                continue
            if free_at('F.Cu', pts, n, W / 2, start=0.3):
                got = ('ball', (bx, by), 'F.Cu', s, pts, False)
                break
    for kind, v in ([] if got else opts):
        for ly in ('In2.Cu', 'In5.Cu', 'B.Cu'):
            for L, s, pts in straight(ref, v, ly):
                if free_at(ly, pts, n, W / 2, start=0.22):
                    got = (kind, v, ly, s, pts, False)
                    break
            if got:
                break
        if got:
            break
    if not got:
        for kind, v in opts + ([('ball', (bx, by))] if not olds else []):
            for s in near_edge_order(ref, v):
                for ly in (('F.Cu',) if kind == 'ball' else ('In2.Cu', 'In5.Cu', 'B.Cu', 'F.Cu')):
                    for tg in targets(ref, s, v)[:14]:
                        pts = bd.path(ly, v, tg, W / 2, {n}, CLR, margin=2.5, half_in=W / 2)
                        if pts and inside(ref, pts):
                            got = (kind, v, ly, s, pts, True)
                            break
                    if got:
                        break
                if got:
                    break
            if got:
                break
    if not got:
        report.append(dict(ref=ref, net=n, ok=False, tried=len(opts)))
        print('%s %s: no escape (%d via options tried)' % (ref, n, len(opts)))
        continue
    kind, v, ly, s, pts, routed = got
    st = []
    if kind == 'new':
        # old dogbone of this ball (mine only) goes: its via, the f.cu stub and anything else of mine on it
        ts = b.Tracks()
        kill = []
        for o in olds:
            for i in range(len(ts)):
                t = ts[i]
                if t.GetNetname() != n or t.m_Uuid.AsString() in user:
                    continue
                if t.GetClass() == 'PCB_VIA':
                    if abs(t.GetPosition().x / MM - o[0]) < 0.02 and abs(t.GetPosition().y / MM - o[1]) < 0.02:
                        kill.append(t)
                elif any(abs(e.x / MM - o[0]) < 0.02 and abs(e.y / MM - o[1]) < 0.02 for e in (t.GetStart(), t.GetEnd())):
                    kill.append(t)
        for t in kill:
            b.Remove(t)
        bd.stage_via(v[0], v[1], n, st, d=0.4, drill=0.2)
        bd.stage_track([(bx, by), v], W, n, 'F.Cu', st)
    bd.stage_track(pts, W, n, ly, st)
    bd.commit(st)
    report.append(dict(ref=ref, net=n, ok=True, via=kind, layer=ly, side=s, routed=routed, end=pts[-1], length=rlib.length(pts)))
    print('%s %s: escaped on %s to the %s edge (%s via, %s, %.1f mm)' % (ref, n, ly, s, kind, 'routed' if routed else 'straight', rlib.length(pts)))
bd.save()
json.dump(report, open(REPORT, 'w'), indent=1)
