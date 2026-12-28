import json
import math
import sys
import time

import pcbnew

import proute
import pslib
import rlib

# planned BGA escape by bus for the STM32 (U11) and for the FPGA (U100) balls of the nets the two share.
# every signal net of the STM32 is ripped, dogbones included (power and ground vias stay). then, per
# package: the outer ring runs straight out on the top layer, the second ring leaves on the top layer
# between two outer balls, and every ball further in gets a via on a free half-cell diagonal and a channel
# of its own to the package edge: a 45 degree hop onto a ball line, then straight out along it. the side
# and layer come from the bus tables below (which edge a bus should leave by, which layer it runs on),
# with the distance to the net's other end as the tie-break. buses are planned in table order, innermost
# balls first. nothing is routed past the escape ends: the bus routing runs afterwards from those ends.
# nets listed in the optional file (one per line) are ripped and planned as well, on either package.
# usage: u11plan.py <board> <report.json> [extra nets file]      (edits the board in place)
PCB, REPORT = sys.argv[1:3]
EXT = 1.2
W_ESC = 0.1
DEBUG = False
FMC = {'In2.Cu': 0, 'In5.Cu': 2, 'B.Cu': 5}
SLOW = {'In2.Cu': 2, 'In5.Cu': 0, 'B.Cu': 2}
# bus prefix -> (side penalties mm, layer penalties mm). first match wins, order is planning priority
BUS = {
    'U11': [
        ('FMC_D',    dict(W=0, N=6, S=6, E=30),  FMC),
        ('FMC_N',    dict(W=0, N=6, S=6, E=30),  FMC),
        ('FMC_CLK',  dict(W=0, N=6, S=6, E=30),  FMC),
        ('FMC_A',    dict(W=3, N=0, S=0, E=30),  {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 5}),
        ('ULPI_',    dict(S=0, W=6, E=10, N=30), {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 3}),
        ('QSPI_',    dict(S=0, E=6, W=8, N=30),  {'In2.Cu': 1, 'In5.Cu': 0, 'B.Cu': 0}),
        ('ETH_',     dict(N=0, W=4, S=10, E=30), {'In2.Cu': 0, 'In5.Cu': 1, 'B.Cu': 4}),
        ('FPGA_',    dict(S=0, W=4, N=6, E=30),  SLOW),
        ('MCU_UART', dict(S=0, W=4, N=6, E=30),  SLOW),
        ('',         dict(W=10, N=0, S=0, E=0),  {'In2.Cu': 3, 'In5.Cu': 0, 'B.Cu': 1}),
    ],
    'U100': [
        ('FMC_',     dict(E=0, N=5, S=5, W=40),  FMC),
        ('FPGA_',    dict(E=0, N=3, S=3, W=40),  SLOW),
        ('MCU_',     dict(E=0, N=3, S=3, W=40),  SLOW),
        ('',         dict(E=0, N=0, S=0, W=0),   SLOW),
    ],
}
# ref, pitch, via diameter, track offsets from a ball line (1.0 mm pitch fits two tracks between vias)
PKG = (('U11', 0.8, 0.4, (0.0,)), ('U100', 1.0, 0.45, (0.1, -0.1, 0.0)))


def router():
    rr = pslib.Router(PCB, ['U11', 'U100'])
    rr.clr = 0.127
    del rlib.BGA_RECTS[:]
    for ref, _, _, _ in PKG:
        c = rr.bd.b.FindFootprintByReference(ref).GetCourtyard(pcbnew.F_CrtYd).BBox()
        rlib.BGA_RECTS.append((c.GetLeft() / 1e6 - 3, c.GetTop() / 1e6 - 3, c.GetRight() / 1e6 + 3, c.GetBottom() / 1e6 + 3, 0.09))
    proute.ESC[:] = [q[:4] for q in rlib.BGA_RECTS]
    return rr


r = router()
bd = r.bd
zs = bd.b.Zones()
planes = {zs[i].GetNetname() for i in range(len(zs)) if not zs[i].GetIsRuleArea()} | {'GND'}
live = lambda n: n and not n.startswith('unconnected') and n not in planes and not n.startswith('+') and not n.endswith('VCAP')
sig = {p.GetNetname() for p in bd.b.FindFootprintByReference('U11').Pads() if live(p.GetNetname())}
if len(sys.argv) > 3:
    sig |= {n for n in open(sys.argv[3]).read().split('\n') if live(n)}
# nets with the wider analog clearance: their pads are kept clear of the top-layer exits
DAC = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for f in bd.b.GetFootprints() for p in f.Pads()
       if 'DAC' in p.GetNetClassName().split(',')]
kill = [it for it in bd.b.Tracks() if it.GetNetname() in sig]
# the old vias and top-layer tracks of each net, as a fallback dogbone where no fresh via spot exists
OLD = {}
for it in kill:
    o = OLD.setdefault(it.GetNetname(), dict(vias=[], tr=[]))
    if it.GetClass() == 'PCB_VIA':
        o['vias'].append((it.GetPosition().x / 1e6, it.GetPosition().y / 1e6, it.GetWidth(pcbnew.F_Cu) / 1e6))
    elif it.GetLayer() == pcbnew.F_Cu:
        o['tr'].append((it.GetStart().x / 1e6, it.GetStart().y / 1e6, it.GetEnd().x / 1e6, it.GetEnd().y / 1e6))
for it in kill:
    bd.b.Remove(it)
bd.save()
print('signal nets %d, ripped %d items' % (len(sig), len(kill)), flush=True)
r = router()
bd = r.bd
t0 = time.time()
report = {}
# tracks on the plane layers: the router library only knows the four signal layers, a new via must miss these too
PL = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 2e6, t.GetNetname())
      for t in bd.b.Tracks() if t.GetClass() != 'PCB_VIA' and bd.b.GetLayerName(t.GetLayer()) not in rlib.LAYERS]


def plane_clear(x, y, n, rv):
    for (x0, y0, x1, y1, hw, tn) in PL:
        if tn == n or min(x0, x1) - 1 > x or max(x0, x1) + 1 < x or min(y0, y1) - 1 > y or max(y0, y1) + 1 < y:
            continue
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        u = 0 if L2 == 0 else max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / L2))
        if math.hypot(x - x0 - u * dx, y - y0 - u * dy) < max(rv + hw + 0.1, 0.1 + 0.2 + hw) + 0.01:
            return False
    return True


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
            if ly == 'F.Cu' and any(math.hypot(px - dx, py - dy) < 0.57 for dx, dy in DAC):
                return False
    return True


def plan(ref, P, VIA_D, OFFS):
    table = BUS[ref]

    def bus_of(n):
        s = n.split('/')[-1]
        for k, (pre, sp, lp) in enumerate(table):
            if s.startswith(pre):
                return k, sp, lp

    B = [(p.GetNumber(), p.GetNetname(), p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
         for p in bd.b.FindFootprintByReference(ref).Pads()]
    xs, ys = [q[2] for q in B], [q[3] for q in B]
    X0, Y0, XN, YN = min(xs), min(ys), max(xs), max(ys)
    NI = int(round((XN - X0) / P))
    H = P / 2
    gi = lambda x: int(round((x - X0) / P))
    gj = lambda y: int(round((y - Y0) / P))
    dest = {}
    for n in sig:
        pts = [t[1] for t in r.terms(n) if not t[0].startswith(ref + ':')]
        if pts:
            dest[n] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    items = [(n, num, x, y, min(gi(x), NI - gi(x), gj(y), NI - gj(y))) for (num, n, x, y) in B if n in sig and n in dest]
    rep, nofit = {}, []

    def cost(q, n, sp, lp):
        ex = q[3][-1]
        L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(q[3], q[3][1:]))
        return q[0] + L + 0.3 * (abs(ex[0] - dest[n][0]) + abs(ex[1] - dest[n][1])) + sp[q[1]] + lp.get(q[2], 0.0)

    def take(n, num, ring, k, cand, sp, lp, via):
        for q in cand:
            q[0] = cost(q, n, sp, lp)
        cand.sort(key=lambda q: q[0])
        for cst, side, ly, path in cand:
            if free(n, ly, path):
                st = []
                bd.stage_track(path, W_ESC, n, ly, st)
                bd.commit(st)
                rep[n] = dict(ball=num, bus=table[k][0] or 'other', side=side, layer=ly, end=path[-1], ring=ring, via=via)
                return True
        return False

    # 1) the two outer rings on the top layer, no via
    inner = []
    for n, num, x, y, ring in sorted(items, key=lambda it: (it[4], bus_of(it[0])[0])):
        k, sp, lp = bus_of(n)
        i, j = gi(x), gj(y)
        cand = []       # [cost, side, layer, path]
        if ring == 0:
            for e in (EXT, 0.6):
                for side, ok, path in (('W', i == 0, [(x, y), (X0 - e, y)]), ('E', i == NI, [(x, y), (XN + e, y)]),
                                       ('N', j == 0, [(x, y), (x, Y0 - e)]), ('S', j == NI, [(x, y), (x, YN + e)])):
                    if ok:
                        cand.append([EXT - e, side, 'F.Cu', path])
        elif ring == 1:
            for side, ok, ux, uy in (('W', i == 1, -1, 0), ('E', i == NI - 1, 1, 0), ('N', j == 1, 0, -1), ('S', j == NI - 1, 0, 1)):
                if ok:
                    for e in (EXT, 0.6):
                        for sh in (-H, H):
                            mid = (x + H * ux + sh * abs(uy), y + H * uy + sh * abs(ux))
                            end = ((X0 - e if ux < 0 else XN + e) if ux else mid[0], (Y0 - e if uy < 0 else YN + e) if uy else mid[1])
                            cand.append([EXT - e, side, 'F.Cu', [(x, y), mid, end]])
        if not (cand and take(n, num, ring, k, cand, sp, lp, False)):
            if ring == 0:
                nofit.append(n)
                print('  no channel %s %s %s ring 0' % (ref, num, n), flush=True)
            else:
                inner.append((n, num, x, y, ring))

    # 2) a dogbone via for every ball left, before any channel is laid: balls with the fewest free spots first
    def spots(n, x, y):
        out = []
        for kk in (H, H - 0.1, H + 0.1):
            for sx in (-kk, kk):
                for sy in (-kk, kk):
                    vx, vy = x + sx, y + sy
                    if (proute.via_spot_exact(bd, vx, vy, n, r=VIA_D / 2, clr=0.09, min_pitch=VIA_D + 0.1) and plane_clear(vx, vy, n, VIA_D / 2)
                            and free(n, 'F.Cu', [(x, y), (vx, vy)])):
                        # centred spots first, then the one that points at the net's other end
                        out.append((abs(kk - H) * 10 + 0.01 * math.hypot(vx - dest[n][0], vy - dest[n][1]), vx, vy))
        return sorted(out)

    count = {it: len(spots(it[0], it[2], it[3])) for it in inner}
    bone = {}
    for it in sorted(inner, key=lambda it: (count[it], -it[4])):
        n, num, x, y, ring = it
        sp_ = spots(n, x, y)
        if not sp_:
            # the old dogbone: its via if the spot is still clear, with the old top-layer tracks between ball and via
            got = None
            for (ox, oy, od) in sorted(OLD.get(n, {}).get('vias', []), key=lambda v: math.hypot(v[0] - x, v[1] - y)):
                if math.hypot(ox - x, oy - y) > 1.6:
                    break
                if not (proute.via_spot_exact(bd, ox, oy, n, r=od / 2, clr=0.09, min_pitch=od + 0.09) and plane_clear(ox, oy, n, od / 2)):
                    continue
                trs = [t for t in OLD[n]['tr'] if all(math.hypot(px - x, py - y) < 1.7 for px, py in ((t[0], t[1]), (t[2], t[3])))]
                if trs and all(free(n, 'F.Cu', [(t[0], t[1]), (t[2], t[3])]) for t in trs):
                    got = (ox, oy, od, trs)
                    break
            if not got:
                nofit.append(n)
                print('  no via spot %s %s %s ring %d' % (ref, num, n, ring), flush=True)
                continue
            st = []
            for t in got[3]:
                bd.stage_track([(t[0], t[1]), (t[2], t[3])], W_ESC, n, 'F.Cu', st)
            bd.stage_via(got[0], got[1], n, st, d=got[2])
            bd.commit(st)
            bone[it] = (got[0], got[1])
            continue
        _, vx, vy = sp_[0]
        st = []
        bd.stage_track([(x, y), (vx, vy)], W_ESC, n, 'F.Cu', st)
        bd.stage_via(vx, vy, n, st, d=VIA_D)
        bd.commit(st)
        bone[it] = (vx, vy)

    # 3) a channel from each via to the package edge, buses in table order, innermost first
    for it in sorted(bone, key=lambda it: (bus_of(it[0])[0], -it[4])):
        n, num, x, y, ring = it
        k, sp, lp = bus_of(n)
        vx, vy = bone[it]
        ci, cj = int(math.floor((vx - X0) / P)), int(math.floor((vy - Y0) / P))
        cand = []
        for ly in lp:
            for o in OFFS:
                for jj in (cj, cj + 1):
                    yl = Y0 + jj * P + o
                    h = abs(vy - yl)
                    cand.append([0.0, 'W', ly, [(vx, vy), (vx - h, yl), (X0 - EXT, yl)]])
                    cand.append([0.0, 'E', ly, [(vx, vy), (vx + h, yl), (XN + EXT, yl)]])
                for ii in (ci, ci + 1):
                    xl = X0 + ii * P + o
                    h = abs(vx - xl)
                    cand.append([0.0, 'N', ly, [(vx, vy), (xl, vy - h), (xl, Y0 - EXT)]])
                    cand.append([0.0, 'S', ly, [(vx, vy), (xl, vy + h), (xl, YN + EXT)]])
        if not take(n, num, ring, k, cand, sp, lp, True):
            nofit.append(n)
            print('  dogbone only %s %s %s ring %d' % (ref, num, n, ring), flush=True)
    tab = {}
    for n, e in rep.items():
        tab.setdefault(e['bus'], {}).setdefault(e['side'] + ' ' + e['layer'][:3], []).append(n)
    for bus, v in tab.items():
        print('  %-9s' % bus, {k: len(v[k]) for k in sorted(v)})
    print('%s: escapes %d (%d with a via), no channel %d: %s (%.0fs)' % (ref, len(rep), sum(e['via'] for e in rep.values()), len(nofit), ' '.join(nofit), time.time() - t0), flush=True)
    report[ref] = dict(escapes=rep, nofit=nofit)


for ref, P, VIA_D, OFFS in PKG:
    plan(ref, P, VIA_D, OFFS)
bd.save()
json.dump(report, open(REPORT, 'w'), indent=1)
