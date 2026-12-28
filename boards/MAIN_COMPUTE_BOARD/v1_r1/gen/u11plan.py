import json
import math
import sys
import time

import pcbnew

import proute
import pslib
import rlib

# planned STM32 (U11) escape by bus. every signal net of the package is ripped (its dogbone and whatever
# lies under the FPGA stay), then each dogbone via gets a channel of its own to the package edge: a half
# cell diagonal onto a ball line, then straight out along it. the side and layer come from the bus table
# below (which edge the bus should leave by, which layer it should run on), with the distance to the
# net's other end as the tie-break. innermost vias are planned first within each bus, buses in table order.
# nothing is routed past the escape ends: the bus routing runs afterwards from those ends.
# usage: u11plan.py <board> <report.json>      (edits the board in place)
PCB, REPORT = sys.argv[1:3]
KEEP_BONES = len(sys.argv) > 3 and sys.argv[3] == 'keep'    # keep the existing dogbone vias instead of re-fanning
P = 0.8
EXT = 1.2
FM = float(sys.argv[4]) if len(sys.argv) > 4 else 2.5     # kept breakout margin round the fpga ball field
W_ESC = 0.1
# bus prefix -> (side penalties mm, layer penalties mm). first match wins, order is planning priority
BUS = [
    ('FMC_D',     dict(W=0, N=6, S=6, E=30),   {'In2.Cu': 0, 'In5.Cu': 2, 'B.Cu': 5}),
    ('FMC_N',     dict(W=0, N=6, S=6, E=30),   {'In2.Cu': 0, 'In5.Cu': 2, 'B.Cu': 5}),
    ('FMC_CLK',   dict(W=0, N=6, S=6, E=30),   {'In2.Cu': 0, 'In5.Cu': 2, 'B.Cu': 5}),
    ('FMC_A',     dict(W=3, N=0, S=0, E=30),   {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 5}),
    ('ULPI_',     dict(S=0, W=6, E=10, N=30),  {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 3}),
    ('QSPI_',     dict(S=0, E=6, W=8, N=30),   {'In2.Cu': 1, 'In5.Cu': 0, 'B.Cu': 0}),
    ('ETH_',      dict(N=0, W=4, S=10, E=30),  {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 4}),
    ('FPGA_',     dict(S=0, W=4, N=6, E=30),   {'In2.Cu': 2, 'In5.Cu': 0, 'B.Cu': 2}),
    ('MCU_UART',  dict(S=0, W=4, N=6, E=30),   {'In2.Cu': 2, 'In5.Cu': 0, 'B.Cu': 2}),
    ('',          dict(W=10, N=0, S=0, E=0),   {'In2.Cu': 3, 'In5.Cu': 0, 'B.Cu': 1}),
]


def bus_of(n):
    s = n.split('/')[-1]
    for k, (pre, sp, lp) in enumerate(BUS):
        if s.startswith(pre):
            return k, sp, lp


r = pslib.Router(PCB, ['U11', 'U100'])
r.clr = 0.127
c = r.bd.b.FindFootprintByReference('U11').GetCourtyard(pcbnew.F_CrtYd).BBox()
rlib.BGA_RECTS.append((c.GetLeft() / 1e6 - 3, c.GetTop() / 1e6 - 3, c.GetRight() / 1e6 + 3, c.GetBottom() / 1e6 + 3, 0.09))
proute.ESC[:] = [q[:4] for q in rlib.BGA_RECTS]
bd = r.bd
zs = bd.b.Zones()
planes = {zs[i].GetNetname() for i in range(len(zs)) if not zs[i].GetIsRuleArea()} | {'GND'}
u11 = bd.b.FindFootprintByReference('U11')
B = [(p.GetNumber(), p.GetNetname(), p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in u11.Pads()]
sig = {q[1] for q in B if q[1] and not q[1].startswith('unconnected') and q[1] not in planes
       and not q[1].startswith('+') and not q[1].endswith('VCAP')}
xs, ys = [q[2] for q in B], [q[3] for q in B]
X0, Y0, XN, YN = min(xs), min(ys), max(xs), max(ys)
NI = int(round((XN - X0) / P))
gi = lambda x: int(round((x - X0) / P))
gj = lambda y: int(round((y - Y0) / P))
ball = {}
for (num, n, x, y) in B:
    if n in sig:
        ball.setdefault(n, []).append((x, y))
f = bd.b.FindFootprintByReference('U100')
ps = [p.GetPosition() for p in f.Pads()]
FB = (min(p.x for p in ps) / 1e6 - FM, min(p.y for p in ps) / 1e6 - FM, max(p.x for p in ps) / 1e6 + FM, max(p.y for p in ps) / 1e6 + FM)
in_fpga = lambda p: FB[0] <= p.x / 1e6 <= FB[2] and FB[1] <= p.y / 1e6 <= FB[3]


def dogbone(it):
    # the via half a cell off its ball, and the short track between the two
    n = it.GetNetname()
    pts = [it.GetPosition()] if it.GetClass() == 'PCB_VIA' else [it.GetStart(), it.GetEnd()]
    if it.GetClass() != 'PCB_VIA' and it.GetLayer() != pcbnew.F_Cu:
        return False
    return all(any(math.hypot(p.x / 1e6 - bx, p.y / 1e6 - by) < 0.75 for bx, by in ball[n]) for p in pts)


kill = []
for it in bd.b.Tracks():
    if it.GetNetname() not in sig or (KEEP_BONES and dogbone(it)):
        continue
    pts = [it.GetPosition()] if it.GetClass() == 'PCB_VIA' else [it.GetStart(), it.GetEnd()]
    if all(in_fpga(p) for p in pts):
        continue
    kill.append(it)
for it in kill:
    bd.b.Remove(it)
bd.save()
print('signal nets %d, ripped %d items' % (len(sig), len(kill)), flush=True)
r = pslib.Router(PCB, ['U11', 'U100'])
r.clr = 0.127
bd = r.bd
dest = {}
for n in sig:
    pts = [t[1] for t in r.terms(n) if not t[0].startswith('U11:')]
    if pts:
        dest[n] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
vias = {}
for (vx, vy, vr, vn) in bd.vias:
    vias.setdefault(vn, []).append((vx, vy))
items = []
for (num, n, x, y) in B:
    if n not in sig or n not in dest:
        continue
    dv = sorted((math.hypot(v[0] - x, v[1] - y), v) for v in vias.get(n, []) if 0.3 < math.hypot(v[0] - x, v[1] - y) < 0.75)
    if dv:
        vx, vy = dv[0][1]
        items.append((n, num, 'via', (vx, vy, int(math.floor((vx - X0) / P)), int(math.floor((vy - Y0) / P)))))
    elif min(gi(x), NI - gi(x), gj(y), NI - gj(y)) == 0:
        items.append((n, num, 'ball', (x, y)))
    else:
        items.append((n, num, 'bare', (x, y)))


def candidates(kind, d, lp):
    out = []
    if kind == 'ball':
        x, y = d
        i, j = gi(x), gj(y)
        for side, ok, path in (('W', i == 0, [(x, y), (X0 - EXT, y)]), ('E', i == NI, [(x, y), (XN + EXT, y)]),
                               ('N', j == 0, [(x, y), (x, Y0 - EXT)]), ('S', j == NI, [(x, y), (x, YN + EXT)])):
            if ok:
                out.append((side, 'F.Cu', path))
        return out
    vx, vy, ci, cj = d
    for ly in lp:
        # a 45 degree hop from the via onto a ball line, then straight out along the line
        for j in (cj, cj + 1):
            yl = Y0 + j * P
            h = abs(vy - yl)
            out.append(('W', ly, [(vx, vy), (vx - h, yl), (X0 - EXT, yl)]))
            out.append(('E', ly, [(vx, vy), (vx + h, yl), (XN + EXT, yl)]))
        for i in (ci, ci + 1):
            xl = X0 + i * P
            h = abs(vx - xl)
            out.append(('N', ly, [(vx, vy), (xl, vy - h), (xl, Y0 - EXT)]))
            out.append(('S', ly, [(vx, vy), (xl, vy + h), (xl, YN + EXT)]))
    return out


def free(n, ly, path):
    for (xa, ya), (xb, yb) in zip(path, path[1:]):
        win = (min(xa, xb) - 0.05, min(ya, yb) - 0.05, max(xa, xb) + 0.05, max(ya, yb) + 0.05)
        bl, gx, gy = bd.grid(ly, win, W_ESC / 2, {n}, 0.09, half_in=W_ESC / 2, pours=True)
        k = max(1, int(math.hypot(xb - xa, yb - ya) / 0.02))
        for q in range(k + 1):
            px, py = xa + (xb - xa) * q / k, ya + (yb - ya) * q / k
            jj = min(bl.shape[0] - 1, max(0, int(round((py - gy[0]) / rlib.G))))
            ii = min(bl.shape[1] - 1, max(0, int(round((px - gx[0]) / rlib.G))))
            if bl[jj, ii]:
                return False
    return True


def ring(it):
    if it[2] == 'via':
        return min(it[3][2] + 1, NI - it[3][2], it[3][3] + 1, NI - it[3][3])
    if it[2] == 'bare':
        return min(gi(it[3][0]), NI - gi(it[3][0]), gj(it[3][1]), NI - gj(it[3][1]))
    return -1


def why(n, ly, path):
    # nets whose copper sits in the way of this path
    hit = set()
    for (xa, ya), (xb, yb) in zip(path, path[1:]):
        for (x0, y0, x1, y1, w, tn, tl) in [(t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in bd.tracks if t[6] == ly and t[5] != n]:
            k = max(1, int(math.hypot(xb - xa, yb - ya) / 0.05))
            for q in range(k + 1):
                px, py = xa + (xb - xa) * q / k, ya + (yb - ya) * q / k
                dx, dy = x1 - x0, y1 - y0
                L2 = dx * dx + dy * dy
                u = 0 if L2 == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L2))
                if math.hypot(px - x0 - u * dx, py - y0 - u * dy) < w / 2 + 0.05 + 0.09:
                    hit.add(tn)
                    break
        for (vx, vy, vr, vn) in bd.vias:
            if vn != n:
                dx, dy = xb - xa, yb - ya
                L2 = dx * dx + dy * dy
                u = 0 if L2 == 0 else max(0, min(1, ((vx - xa) * dx + (vy - ya) * dy) / L2))
                if math.hypot(vx - xa - u * dx, vy - ya - u * dy) < vr + 0.05 + 0.09:
                    hit.add('via:' + vn)
    return hit
t0 = time.time()
rep, nofit = {}, []
for it in sorted(items, key=lambda it: (0 if ring(it) <= 1 else 1, bus_of(it[0])[0], -ring(it))):
    n, num, kind, d = it
    k, sp, lp = bus_of(n)
    best = []
    if kind == 'bare':
        # no dogbone yet: one of the four half-cell diagonals that takes a via
        x, y = d
        i, j = gi(x), gj(y)
        # second ring: out on the top layer between two outer balls, no via
        for side, ok, ux, uy in (('W', i == 1, -1, 0), ('E', i == NI - 1, 1, 0), ('N', j == 1, 0, -1), ('S', j == NI - 1, 0, 1)):
            if ok:
                for sh in (-0.4, 0.4):
                    mid = (x + 0.4 * ux + sh * abs(uy), y + 0.4 * uy + sh * abs(ux))
                    end = ((X0 - EXT if ux < 0 else XN + EXT) if ux else mid[0], (Y0 - EXT if uy < 0 else YN + EXT) if uy else mid[1])
                    best.append([-4.0, side, 'F.Cu', [(x, y), mid, end], None])
        for sx in (-0.4, 0.4):
            for sy in (-0.4, 0.4):
                vx, vy = x + sx, y + sy
                if proute.via_spot_exact(bd, vx, vy, n, r=0.2, clr=0.09, min_pitch=0.5) and free(n, 'F.Cu', [(x, y), (vx, vy)]):
                    dd = (vx, vy, int(math.floor((vx - X0) / P)), int(math.floor((vy - Y0) / P)))
                    for side, ly, path in candidates('via', dd, lp):
                        best.append([0, side, ly, path, (x, y, vx, vy)])
    else:
        best = [[0, side, ly, path, None] for side, ly, path in candidates(kind, d, lp)]
    for q in best:
        ex = q[3][-1]
        L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(q[3], q[3][1:]))
        q[0] += L + 0.3 * (abs(ex[0] - dest[n][0]) + abs(ex[1] - dest[n][1])) + sp[q[1]] + lp.get(q[2], 0.0)
    best.sort(key=lambda q: q[0])
    for cst, side, ly, path, bone in best:
        if free(n, ly, path):
            st = []
            if bone:
                bd.stage_track([(bone[0], bone[1]), (bone[2], bone[3])], W_ESC, n, 'F.Cu', st)
                bd.stage_via(bone[2], bone[3], n, st, d=0.4)
            bd.stage_track(path, W_ESC, n, ly, st)
            bd.commit(st)
            rep[n] = dict(ball=num, bus=BUS[k][0] or 'other', side=side, layer=ly, end=path[-1], ring=ring(it), via=bool(bone) or kind == 'via')
            break
    else:
        nofit.append(n)
        blk = {}
        for cst, side, ly, path, bone in best[:6]:
            blk[side + ' ' + ly[:3]] = sorted(why(n, ly, path))[:4]
        print('no channel', num, n, 'ring', ring(it), blk if best else 'no via spot', flush=True)
bd.save()
json.dump(dict(escapes=rep, nofit=nofit), open(REPORT, 'w'), indent=1)
tab = {}
for n, e in rep.items():
    tab.setdefault(e['bus'], {}).setdefault(e['side'] + ' ' + e['layer'][:3], []).append(n)
for bus, v in tab.items():
    print('%-9s' % bus, {k: len(x) for k, x in sorted(v.items())})
print('escapes %d (%d with a via), no channel %d: %s (%.0fs)' % (len(rep), sum(e['via'] for e in rep.values()), len(nofit), ' '.join(nofit), time.time() - t0))
