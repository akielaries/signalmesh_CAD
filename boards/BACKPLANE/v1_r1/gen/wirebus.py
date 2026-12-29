import os
import sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import Geo  # noqa: E402

# second set of slot buses (docs/slot.md) on an existing backplane board, edit in place:
# each bus is one straight lane on In2 in the gap between two connector pin rows, with a short tap to
# its pin on every slot. chains run slot to slot, also on In2. a lane steps round any via in its way.
# nothing that is already on the board is moved. usage: wirebus.py <board in> <board out>
SRC, DST = sys.argv[1:3]
SLOTS, X0, DX, Y1, P = 6, 100.0, 26.6, 56.0, 2.54
COL = {'a': 0.0, 'b': 2.54, 'c': 5.08}
W, OFF = 0.2, 0.2
# pin -> (net, side of the row the lane runs on: -1 above, +1 below)
BUS = {'a4': 'BP_TDM_BCLK', 'c4': 'BP_TDM_FS', 'a8': 'BP_TDM_D0', 'c8': 'BP_TDM_D1',
       'a10': 'BP_LINK3', 'c10': 'BP_LINK4', 'a12': 'BP_LINK5', 'c12': 'BP_LINK6', 'c21': 'BP_LINK7',
       'a18': 'BP_TRIG0', 'c18': 'BP_TRIG1', 'a20': 'BP_TRIG2', 'c20': 'BP_TRIG3',
       'a22': 'BP_AUX_UART_TX', 'c22': 'BP_AUX_UART_RX',
       'a24': 'BP_SPI_SCK', 'c24': 'BP_SPI_MOSI', 'a26': 'BP_SPI_MISO',
       'b9': 'BP_JTAG_TCK', 'b11': 'BP_JTAG_TMS'}
# supply lanes take a whole gap: wider track on the gap centre line
PWR = {'a28': 'BP_VNEG', 'c28': 'BP_VNEG', 'a31': 'BP_3V3_AUX', 'c31': 'BP_3V3_AUX'}
WP = 0.5

# hand-planned pieces: the jtag tms lane threads between the four ground vias of the clock block
THREAD = {'BP_JTAG_TMS': [(170.6, 0.0), (171.32, 0.72), (173.5, 0.72), (173.8, 1.02), (176.0, 1.02), (177.02, 0.0)]}

b = pcbnew.LoadBoard(SRC)
g = Geo(SRC)
IN2 = b.GetLayerID('In2.Cu')
CLR = 0.16
mm = lambda v: int(round(v * 1e6))
px = lambda col, k: X0 + DX * k + COL[col]
py = lambda i: Y1 + P * (i - 1)
slots = sorted([f for f in b.GetFootprints() if f.GetValue().startswith('SLOT')], key=lambda f: f.GetPosition().x)
assert len(slots) == SLOTS
pads = [{p.GetNumber(): p for p in f.Pads()} for f in slots]
for k in range(SLOTS):
    q = pads[k]['a1'].GetPosition()
    assert abs(q.x / 1e6 - px('a', k)) < 0.01 and abs(q.y / 1e6 - py(1)) < 0.01, 'slot %d is not where expected' % k
failed = []


def net(name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


def lay(name, pts, w):
    # add a checked polyline to the board and to the obstacle list
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if abs(xa - xb) < 1e-9 and abs(ya - yb) < 1e-9:
            continue
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(mm(xa), mm(ya))); t.SetEnd(pcbnew.VECTOR2I(mm(xb), mm(yb)))
        t.SetWidth(mm(w)); t.SetLayer(IN2); t.SetNet(net(name)); b.Add(t)
        g.add('In2.Cu', xa, ya, xb, yb, w, name)


def take(k, pin, name):
    p = pads[k][pin]
    assert p.GetNetname() == '' or p.GetNetname().startswith('unconnected'), 'slot %d %s already carries %s' % (k, pin, p.GetNetname())
    p.SetNet(net(name))
    # the pad is this net's own copper from now on
    q = p.GetPosition()
    for ly in g.obs:
        g.obs[ly] = [o if not (abs(o[0] - q.x / 1e6) < 0.01 and abs(o[1] - q.y / 1e6) < 0.01 and o[0] == o[2] and o[1] == o[3]) else o[:5] + (name,) for o in g.obs[ly]]


def run(name, xs, xe, y, w):
    # flat run from xs to xe at y, stepping round obstacles (vias, pads) with 45 degree ramps
    def blockers(yy):
        out = []
        for o in g.obs['In2.Cu']:
            if o[5] == name or o[0] != o[2] or o[1] != o[3]:
                continue
            # vias also have a hole clearance rule, so they get a little more room than pads
            need = o[4] + w / 2 + CLR + (0.12 if o[4] < 0.45 else 0.0)
            if xs - need < o[0] < xe + need and abs(o[1] - yy) < need:
                out.append((o[0], o[1], need))
        return sorted(out)
    # obstacles close together are passed in one step
    groups = []
    for o in blockers(y):
        if groups and o[0] - groups[-1][-1][0] < 3.0:
            groups[-1].append(o)
        else:
            groups.append([o])
    pts = [(xs, y)]
    for grp in groups:
        x0, x1 = grp[0][0] - grp[0][2], grp[-1][0] + grp[-1][2]
        done = False
        for sh in sorted((min(oy - need for _, oy, need in grp) - y, max(oy + need for _, oy, need in grp) - y), key=abs):
            a = abs(sh)
            cand = [(x0 - a, y), (x0, y + sh), (x1, y + sh), (x1 + a, y)]
            if cand[0][0] < pts[-1][0] + 0.3 or cand[-1][0] > xe - 0.3 or g.path_clear('In2.Cu', [pts[-1]] + cand, w, name, CLR):
                continue
            pts += cand; done = True
            break
        if not done:
            return None
    pts.append((xe, y))
    return None if g.path_clear('In2.Cu', pts, w, name, CLR) else pts


def tap(name, k, col, i, yl, w):
    pts = [(px(col, k), py(i)), (px(col, k), yl)]
    if g.path_clear('In2.Cu', pts, w, name, CLR):
        failed.append('%s tap slot %d' % (name, k)); return
    lay(name, pts, w)


for pin, name in list(BUS.items()) + list(PWR.items()):
    col, i = pin[0], int(pin[1:])
    side = 1 if col == 'c' else -1
    yl, w = (py(i) + side * P / 2, WP) if pin in PWR else (py(i) + side * (P / 2 - OFF), W)
    for k in range(SLOTS):
        take(k, pin, name)
    # supply lanes start left of slot 0 so the two lanes of one rail can be joined there
    xs = px('a', 0) - 2.2 if pin in PWR else px(col, 0)
    pts = run(name, xs, px(col, SLOTS - 1), yl, w)
    if pts is None and name in THREAD:
        pts = [(xs, yl)] + [(x, yl + dy) for x, dy in THREAD[name]] + [(px(col, SLOTS - 1), yl)]
        if g.path_clear('In2.Cu', pts, w, name, CLR):
            pts = None
    if pts is None and pin not in PWR:
        # other side of the pin row
        yl = py(i) - side * (P / 2 - OFF)
        pts = run(name, xs, px(col, SLOTS - 1), yl, w)
    if pts is None:
        failed.append(name + ' lane'); continue
    lay(name, pts, w)
    for k in range(SLOTS):
        tap(name, k, col, i, yl, w)
for name in sorted(set(PWR.values())):
    ys = sorted(py(int(p[1:])) + (1 if p[0] == 'c' else -1) * P / 2 for p, n in PWR.items() if n == name)
    pts = [(px('a', 0) - 2.2, ys[0]), (px('a', 0) - 2.2, ys[-1])]
    if g.path_clear('In2.Cu', pts, WP, name, CLR):
        failed.append(name + ' join')
    else:
        lay(name, pts, WP)


def chain(name, k0, pin0, k1, pin1, xjs):
    # out of pin0 (slot k0) in the gap above its row, into pin1 (slot k1) in the gap below its row
    i0, i1 = int(pin0[1:]), int(pin1[1:])
    take(k0, pin0, name); take(k1, pin1, name)
    ya, yb = py(i0) - (P / 2 - OFF), py(i1) + (P / 2 - OFF)
    for xj in xjs:
        pts = [(px('b', k0), py(i0)), (px('b', k0), ya), (xj, ya), (xj, yb), (px('b', k1), yb), (px('b', k1), py(i1))]
        if not g.path_clear('In2.Cu', pts, W, name, CLR):
            lay(name, pts, W); return
    failed.append(name)


for k in range(SLOTS - 1):
    xjs = [px('a', k + 1) - d for d in (4.0, 3.2, 4.8, 5.6, 2.4, 6.4, 7.2, 8.0)]
    chain('BP_JTAG_TD_%d' % k, k, 'b15', k + 1, 'b13', xjs)
    chain('BP_DAISY_%d' % k, k, 'b7', k + 1, 'b5', [x - 0.6 for x in xjs])
# jtag return: slot 5 tdo back to slot 0 tdi. along the gap below row 15, round the left-hand end of slot 0
# and into its row 13 pin from above
name = 'BP_JTAG_TD_%d' % (SLOTS - 1)
take(SLOTS - 1, 'b15', name); take(0, 'b13', name)
yb, yt = py(15) + (P / 2 - OFF), py(13) - (P / 2 - OFF)
ok = False
for xw in [px('a', 0) - d for d in (1.6, 2.4, 3.2, 4.0)]:
    back = run(name, xw, px('b', SLOTS - 1), yb, W)
    ends = [[(px('b', SLOTS - 1), py(15)), (px('b', SLOTS - 1), yb)], [(xw, yb), (xw, yt), (px('b', 0), yt), (px('b', 0), py(13))]]
    if back and not any(g.path_clear('In2.Cu', e, W, name, CLR) for e in ends):
        for e in ends + [back]:
            lay(name, e, W)
        ok = True
        break
if not ok:
    failed.append(name)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
print('wirebus: %d bus nets, %d supply nets, %d chain nets; not laid: %s' % (len(BUS), len(set(PWR.values())), 2 * SLOTS - 1, ', '.join(failed) or 'none'))
