import os
import re
import sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import Geo  # noqa: E402

# i2c expander for the per-slot lines (spi chip select on c26, card present on c29), added to an existing
# backplane board in place. the part sits left of slot 0. each slot line is one straight lane in a gap
# between pin rows: chip selects on the back, present lines on the front. lanes are stacked so the slot
# nearest the part is nearest its pin row, which brings them to the part in pin order with no crossings.
# nothing that is already on the board is moved. usage: expander.py <board in> <board out> <netlist>
SRC, DST, NET = sys.argv[1:4]
SLOTS, X0, DX, Y1, P = 6, 100.0, 26.6, 56.0, 2.54
XC = 5.08
CX, CY = 92.6, 122.475          # part centre: its lowest right-hand pin lines up with the slot 0 present lane
PIN, PADX = 0.65, 2.8625
W, CLR = 0.2, 0.16
XE = 96.5                       # fan-in ends here, 0.3 mm off the pad tips
FP = '/usr/share/kicad/footprints'

b = pcbnew.LoadBoard(SRC)
g = Geo(SRC)
F, B = 'F.Cu', 'B.Cu'
mm = lambda v: int(round(v * 1e6))
py = lambda i: Y1 + P * (i - 1)
xc = lambda k: X0 + DX * k + XC
slots = sorted([f for f in b.GetFootprints() if f.GetValue().startswith('SLOT')], key=lambda f: f.GetPosition().x)
assert len(slots) == SLOTS
pads = [{p.GetNumber(): p for p in f.Pads()} for f in slots]
for k in range(SLOTS):
    q = pads[k]['c1'].GetPosition()
    assert abs(q.x / 1e6 - xc(k)) < 0.01 and abs(q.y / 1e6 - py(1)) < 0.01, 'slot %d is not where expected' % k
bad = []


def net(name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


def own(x, y, name):
    # a pad at x, y now belongs to this net
    for ly in g.obs:
        g.obs[ly] = [o[:5] + (name,) if abs((o[0] + o[2]) / 2 - x) < 0.01 and abs((o[1] + o[3]) / 2 - y) < 0.01 else o for o in g.obs[ly]]


def lay(ly, name, pts, w=W):
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        dx, dy = abs(xa - xb), abs(ya - yb)
        assert dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6, 'not 0/45/90: %s' % name
    r = g.path_clear(ly, pts, w, name, CLR)
    if r:
        bad.append('%s on %s: %s' % (name, ly, r))
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(mm(xa), mm(ya))); t.SetEnd(pcbnew.VECTOR2I(mm(xb), mm(yb)))
        t.SetWidth(mm(w)); t.SetLayer(b.GetLayerID(ly)); t.SetNet(net(name)); b.Add(t)
        g.add(ly, xa, ya, xb, yb, w, name)


def via(name, x, y, d=0.6, drill=0.3):
    r = g.via_clear(x, y, d, name, CLR)
    if r:
        bad.append('%s via: %s' % (name, r))
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(pcbnew.F_Cu, mm(d)); v.SetDrill(mm(drill))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(net(name)); b.Add(v)
    g.addvia(x, y, d, name)


# parts, with the reference, nets and schematic link from the netlist
text = open(NET).read()
head, nets = text[:text.index('(libparts')], text[text.index('(nets'):]
comp = {}
for blk in re.split(r'\(comp\s', head)[1:]:
    ref = re.search(r'\(ref "([^"]+)"', blk).group(1)
    sp = re.search(r'\(sheetpath\s*\(names "[^"]*"\)\s*\(tstamps "([^"]*)"\)', blk).group(1)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)[-1]
    extra = {n: v for n, v in re.findall(r'\(field\s*\(name "([^"]+)"\) "([^"]*)"\)', blk) if n not in ('Footprint', 'Description')}
    comp[ref] = (re.search(r'\(value "([^"]*)"', blk).group(1), sp + ts, extra)
pin_net = {}
for blk in re.split(r'\(net\s', nets)[1:]:
    name = re.search(r'\(name "([^"]*)"', blk).group(1)
    for ref, pin in re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        pin_net[(ref, pin)] = name
u = [r for r, v in comp.items() if v[0].startswith('TCA9555')]
assert len(u) == 1
U = u[0]
CAP = [r for (r, p), n in pin_net.items() if r.startswith('C') and b.FindFootprintByReference(r) is None]
assert len(set(CAP)) == 1 and b.FindFootprintByReference(U) is None, 'parts are already on the board'
CAP = CAP[0]


def part(ref, lib, name, x, y, rot):
    f = pcbnew.FootprintLoad(os.path.join(FP, lib + '.pretty'), name)
    f.SetReference(ref); f.SetValue(comp[ref][0])
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(comp[ref][1]))
    for name, val in comp[ref][2].items():
        f.SetField(name, val)
        f.GetField(name).SetVisible(False)
    f.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); f.SetOrientationDegrees(rot)
    b.Add(f)
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n:
            p.SetNet(net(n))
        q = p.GetPosition(); bb = p.GetBoundingBox(); w, h = bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
        sg = (q.x / 1e6 - w / 2, q.y / 1e6, q.x / 1e6 + w / 2, q.y / 1e6, h) if w >= h else (q.x / 1e6, q.y / 1e6 - h / 2, q.x / 1e6, q.y / 1e6 + h / 2, w)
        g.add(F, *sg, p.GetNetname())
    return f


chip = part(U, 'Package_SO', 'TSSOP-24_4.4x7.8mm_P0.65mm', CX, CY, 0)
cap = part(CAP, 'Capacitor_SMD', 'C_0603_1608Metric', 95.55, 116.72, 90)
cpad = {p.GetNumber(): (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetNetname()) for p in cap.Pads()}
assert cpad['1'][1] > cpad['2'][1] and cpad['1'][2] == '+3V3', cpad
upad = {int(p.GetNumber()): (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in chip.Pads()}
assert abs(upad[1][0] - (CX - PADX)) < 1e-3 and abs(upad[13][1] - (CY + 5.5 * PIN)) < 1e-3 and upad[13][0] > CX
XL, XR = CX - PADX, CX + PADX

# supply, address straps and ground
lay(F, '+3V3', [(88.0, cpad['1'][1]), (cpad['1'][0], cpad['1'][1]), (cpad['1'][0], upad[24][1])], 0.3)
for pin in (2, 3):
    lay(F, '+3V3', [upad[pin], (88.0, upad[pin][1])])
lay(F, 'GND', [(cpad['2'][0], cpad['2'][1]), (cpad['2'][0], 114.75)], 0.3)
via('GND', cpad['2'][0], 114.75)
lay(F, 'GND', [upad[21], (97.05, upad[21][1])])
via('GND', 97.05, upad[21][1])
lay(F, 'GND', [upad[12], (CX - 1.15, upad[12][1])])
via('GND', CX - 1.15, upad[12][1])

# i2c from the slot 0 pins: data straight off a25, clock off the start of its lane below row 25
sda, scl = pads[0]['a25'], pads[0]['c25']
assert sda.GetNetname() == 'BP_SDA' and scl.GetNetname() == 'BP_SCL'


def fan(name, xs, ys, pin, ly=F):
    # from xs, ys west to the pad of a right-hand pin, with one 45 degree step
    yp = upad[pin][1]
    d = abs(yp - ys)
    pts = [(xs, ys)] + ([(XE + d, ys), (XE, yp)] if d > 1e-6 else []) + [(XR, yp)]
    return pts


lay(F, 'BP_SDA', fan('BP_SDA', X0, py(25), 23))
lay(F, 'BP_SCL', fan('BP_SCL', xc(0), py(25) + P / 2, 22))

# lane positions, nearest the pin row first: two per gap, 0.2 mm either side of the gap centre
lane = lambda row, k: py(row) - P / 2 - P * (k // 2) + (0.2 if k % 2 == 0 else -0.2)
HOOK = 1.5


def start(k, row, y):
    # slot pin up to its lane: straight up for the two nearest lanes, round the end of the column otherwise
    x = xc(k)
    return [(x, py(row)), (x, y)] if abs(y - py(row)) < P / 2 else [(x, py(row)), (x + HOOK, py(row)), (x + HOOK, y)]


for k in range(SLOTS):
    # card present: front, gaps above row 29, straight into port 1
    name = 'S%d_PRESENT_N' % k
    p = pads[k]['c29']
    assert p.GetNetname() == '' or p.GetNetname().startswith('unconnected'), p.GetNetname()
    p.SetNet(net(name)); own(xc(k), py(29), name)
    y = lane(29, k)
    lay(F, name, start(k, 29, y) + fan(name, xc(k), y, 13 + k)[1:])
for k in range(SLOTS):
    # chip select: back, gaps above row 26, to a via under the part beside its port 0 pin
    name = 'S%d_SPI_CS_N' % k
    p = pads[k]['c26']
    assert p.GetNetname() == '' or p.GetNetname().startswith('unconnected'), p.GetNetname()
    p.SetNet(net(name)); own(xc(k), py(26), name)
    y = lane(26, k)
    xv, yv = CX + 1.45 - 0.61 * k, upad[4 + k][1]
    pts = start(k, 26, y)
    if k in (2, 3):
        # these two step down to pass below an existing ground via
        xs = 98.6 - (0.166 if k == 3 else 0.0)
        pts += [(xs, y), (xs - 0.94, y + 0.94)]
        y += 0.94
    lay(B, name, pts + [(xv, y), (xv, yv)])
    lay(F, name, [upad[4 + k], (xv, yv)])
    via(name, xv, yv)

for f, x, y in ((chip, CX - 2.0, CY + 5.0), (cap, 93.2, 116.8)):
    r = f.Reference()
    r.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); r.SetTextAngleDegrees(0)
    r.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); r.SetTextThickness(mm(0.12))
t = pcbnew.PCB_TEXT(b)
t.SetText('0x26'); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(pcbnew.VECTOR2I(mm(CX + 1.7), mm(CY + 5.0)))
t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.12)); b.Add(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
print('expander: %s and %s placed, %d slot lines; problems: %s' % (U, CAP, 2 * SLOTS, '; '.join(bad) or 'none'))
