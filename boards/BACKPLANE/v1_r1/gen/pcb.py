import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# backplane board from the netlist, fully scripted: outline, slot connectors on a 26.6 mm pitch, a current
# monitor block above each slot, power entry and the ethernet uplink jack at the left, the ethernet switch
# block between them and slot 0, bus termination at both ends of the bus. all copper is drawn except the
# switch nets, which are placed only and routed by hand. everything is on the front except four thin lines
# along the top on the back (monitor i2c, alert, 3V3) and one pair of short power hops where the uplink
# pairs cross the power lane; the rest of the back is one ground plane. usage: pcb.py <out.net> <board.kicad_pcb>
NET, PCB = sys.argv[1:3]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
FPDIR = '/usr/share/kicad/footprints/'
SLOTS, PITCH = 6, 26.6                 # 1.6 mm cards on 25 mm m3 standoffs
X0, Y0 = 30.0, 30.0
LOGO_AT = (X0 + 15.75, Y0 + 98.3)
RAIL = 0.0                             # extra strip along the top and bottom edges (none)
SWW = 22.0                             # extra width between the power entry and slot 0 for the switch block
XS, YS = X0 + 48.0 + SWW, Y0 + RAIL + 26.0   # pin a1 of slot 0
W = 48.0 + SWW + (SLOTS - 1) * PITCH + 5.08 + 14.0
H = RAIL + 26.0 + 31 * 2.54 + 9.0 + RAIL
# uplink jack: pin 1 position, so the courtyard front sits on the left edge
PXJ, PYJ = X0 + 17.76, Y0 + 69.4
# power lane beside the jack pins (+5V, +3V3); it runs on the back between HOP so the uplink pairs can cross
X5L, X3L = X0 + 23.5, X0 + 25.0
HOP = (Y0 + 55.6, Y0 + 66.6)
X3B = XS - 12.0                        # 3V3 from the regulator up to the rs-485 bias
YT = Y0 + 103.5                        # +5V trunk along the bottom
Y3 = Y0 + 99.9                         # 3V3 regulator output level
# switch block: chip centre, series capacitor column (top capacitor), link led rows, 3V3 module pin 1
SWX, SWY = X0 + 42.5, Y0 + 71.5
XCC, YCC, CPITCH, CGAP = XS - 14.7, Y0 + 36.0, 1.51, 0.25
XLED, YLED, LPITCH = X0 + 27.8, SWY - 6.4, 2.05
XM, YM = X0 + 47.0, Y0 + 32.0
RING = 2.2                             # supply pin pad to decoupling capacitor centre
nets, comps = netlist(NET)
txt = open(NET).read()
info = {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\n\t\t\)', txt, re.S):
    blk = m.group(2)
    sp = re.search(r'\(sheetpath\s*\(names "([^"]*)"\)\s*\(tstamps "([^"]*)"\)', blk)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)
    info[m.group(1)] = (sp.group(1).strip('/') if sp else '', (sp.group(2) if sp else '/') + ts[-1])
pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
short = lambda n: n.split('/')[-1]

b = pcbnew.NewBoard(PCB)
ds = b.GetDesignSettings()
ds.m_MinClearance = int(0.15 * MM)
ds.m_MinResolvedSpokes = 1             # ground pins are solid on the back plane; the front fill is extra
b.GetAllNetClasses()['Default'].SetClearance(int(0.15 * MM))
r = pcbnew.PCB_SHAPE(b)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetStart(V(X0, Y0))
r.SetEnd(V(X0 + W, Y0 + H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(int(0.1 * MM))
b.Add(r)
netobj = {}


def net(n):
    if n not in netobj:
        netobj[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(netobj[n])
    return netobj[n]


def silk(text, x, y, size=1.0, just=None, rot=0):
    t = pcbnew.PCB_TEXT(b)
    t.SetTextAngleDegrees(rot)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(V(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
    t.SetTextThickness(int(0.15 * size * MM))
    if just == 'left':
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t)


fps = {}
for ref, (val, fpid) in comps.items():
    lib, name = fpid.split(':', 1)
    f = pcbnew.FootprintLoad(FPDIR + lib + '.pretty', name)
    if 'HR911105A' in name:
        # the kicad library has no model for this jack: use the project's copy
        m3 = pcbnew.FP_3DMODEL()
        m3.m_Filename = '${KIPRJMOD}/3dmodels/RJ45-TH_HR911105A.step'
        m3.m_Offset = pcbnew.VECTOR3D(4.45, -4.35, 0)
        f.Models().clear()
        f.Models().push_back(m3)
    f.SetReference(ref)
    f.SetValue(val)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(info[ref][1]))
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n:
            p.SetNet(net(n))
    f.SetPosition(V(10, 10))
    b.Add(f)
    fps[ref] = f
num = lambda ref: int(re.sub(r'\D', '', ref))
pos = lambda f, n: [(p.GetPosition().x / MM, p.GetPosition().y / MM) for p in f.Pads() if p.GetNumber() == n][0]


def place(ref, x, y, rot=0):
    fps[ref].SetOrientationDegrees(rot)
    fps[ref].SetPosition(V(x, y))


slot = {}
for ref, f in fps.items():
    if comps[ref][0].startswith('SLOT'):
        i = int(comps[ref][0][4:])
        for rot in (0, 90, 180, 270):
            f.SetOrientationDegrees(rot)
            a1, a2, c1 = pos(f, 'a1'), pos(f, 'a2'), pos(f, 'c1')
            if a2[1] - a1[1] > 2 and c1[0] - a1[0] > 4:
                break
        q = f.GetPosition()
        f.SetPosition(V(q.x / MM + XS + i * PITCH - a1[0], q.y / MM + YS - a1[1]))
        slot[i] = f
        silk('SLOT%d%s' % (i, ' COMPUTE' if i == 0 else ''), XS + i * PITCH + 5.08 + 5.6, YS + 15.5 * 2.54, 1.5, rot=90)
# per-slot monitor block above the connector: ina226 over the b column, shunt upright to its right (12 V in at
# the top pad, out to the slot at the bottom pad), bulk cap beside the shunt, decoupling cap to the left
left = []
eth = []                               # switch sheet: placed by eth_switch()
mon = {}
for ref, f in sorted(fps.items()):
    sheet = info[ref][0]
    if comps[ref][0].startswith('SLOT') or ref.startswith('H'):
        continue
    if sheet.startswith('SLOT'):
        i = int(sheet[4:])
        x = XS + i * PITCH + 2.54
        m_ = mon.setdefault(i, {'x': x})
        if ref.startswith('R'):
            m_['shunt'] = ref
            for rot in (90, 270):
                place(ref, x + 6.0, Y0 + 13.0, rot)
                if min(f.Pads(), key=lambda p: p.GetPosition().y).GetNetname() == 'VBUS':
                    break
        elif ref.startswith('U'):
            m_['ina'] = ref
            for rot in (0, 180):
                place(ref, x, Y0 + 13.0, rot)
                if pos(f, '1')[0] < x:
                    break
            silk(comps[ref][0].split()[-1], x + 0.3, Y0 + 10.4, 0.8)
        elif '10uF' in comps[ref][0]:
            m_['bulk'] = ref
        else:
            m_['dec'] = ref
    elif sheet == 'ETH':
        eth.append(ref)
    else:
        left.append(ref)
# power entry down the left edge: banana sockets, barrel jack; then fuse, bulk cap and the 5 V module in a column
ban = sorted((r_ for r_ in left if 'Banana' in comps[r_][1]), key=num)
for k, ref in enumerate(ban):
    place(ref, X0 + 9.0, Y0 + RAIL + 17.0 + k * 15.0)
    silk(comps[ref][0], X0 + 9.0, Y0 + RAIL + 17.0 + k * 15.0 + 7.3, 1.2)
jack = [r_ for r_ in left if 'BarrelJack' in comps[r_][1]][0]
place(jack, X0 + 10.5, Y0 + RAIL + 48.0)
silk('VIN 9-24V', X0 + 10.0, Y0 + RAIL + 58.5, 1.2)
col = [[r_ for r_ in left if r_.startswith('F')][0], [r_ for r_ in left if 'CP_Radial' in comps[r_][1]][0],
       [r_ for r_ in left if 'R-78E' in comps[r_][0]][0]]
for ref, y, lab in zip(col, (10.0, 24.0, 42.0), ('FUSE 5A', '', '5V 0.5A')):
    place(ref, X0 + 24.5, Y0 + RAIL + y)
    if lab.startswith('FUSE'):
        silk(lab, X0 + 24.5, Y0 + RAIL + y + 4.0, 1.0)
    elif lab:
        silk(lab, X0 + 22.5, Y0 + RAIL + y + 7.5, 1.0)       # left of the trunk
done = set(ban) | {jack} | set(col)
def other(ref, pin):
    return short(pin_net.get((ref, pin), ''))


# plated holes: corners, then the top and bottom rows between the slots
hs = sorted((r_ for r_ in fps if r_.startswith('H')), key=num)
spots = [(4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)]
assert len(hs) == 4
for ref, (x, y) in zip(hs, spots):
    place(ref, X0 + x, Y0 + y)


def track(a, z, w, layer, n):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(*a))
    t.SetEnd(V(*z))
    t.SetWidth(int(w * MM))
    t.SetLayer(layer)
    t.SetNet(net(n))
    b.Add(t)


def via(x, y, n, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y))
    v.SetWidth(pcbnew.F_Cu, int(d * MM))
    v.SetDrill(int(drill * MM))
    v.SetNet(net(n))
    b.Add(v)


def poly(pts, w, layer, n):
    # right-angle corners are cut to 45 degree chamfers where both legs are long enough
    pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
    out = [pts[0]]
    cmax = max(0.3, min(1.0, w))
    for a_, b_, c_ in zip(pts, pts[1:], pts[2:]):
        d1 = (b_[0] - a_[0], b_[1] - a_[1])
        d2 = (c_[0] - b_[0], c_[1] - b_[1])
        l1, l2 = (d1[0] ** 2 + d1[1] ** 2) ** 0.5, (d2[0] ** 2 + d2[1] ** 2) ** 0.5
        square = abs(d1[0] * d2[0] + d1[1] * d2[1]) < 1e-9 and (abs(d1[0]) < 1e-9 or abs(d1[1]) < 1e-9)
        c = min(cmax, l1 / 2.2, l2 / 2.2)
        if square and c >= 0.15:
            out.append((b_[0] - d1[0] / l1 * c, b_[1] - d1[1] / l1 * c))
            out.append((b_[0] + d2[0] / l2 * c, b_[1] + d2[1] / l2 * c))
        else:
            out.append(b_)
    out.append(pts[-1])
    for a_, z_ in zip(out, out[1:]):
        if a_ != z_:
            track(a_, z_, w, layer, n)


def ref_at(ref, x, y, rot=0, show=True):
    r_ = fps[ref].Reference()
    r_.SetVisible(show)
    r_.SetTextSize(pcbnew.VECTOR2I(int(0.8 * MM), int(0.8 * MM)))
    r_.SetTextThickness(int(0.12 * MM))
    r_.SetPosition(V(x, y))
    r_.SetTextAngleDegrees(rot)


def pad_of(ref, n):
    for p in fps[ref].Pads():
        if short(p.GetNetname()) == n:
            return (p.GetPosition().x / MM, p.GetPosition().y / MM)


def full(ref, n):
    return [p.GetNetname() for p in fps[ref].Pads() if short(p.GetNetname()) == n][0]


def turn(ref, x, y, rots, n, side):
    # place ref, trying rots until its pad on net n is on the wanted side (-1 left / up, +1 right / down)
    for rot in rots:
        place(ref, x, y, rot)
        px, py = pad_of(ref, n)
        if ((px - x) if rot in (0, 180) else (py - y)) * side > 0:
            return
    raise SystemExit('cannot orient ' + ref)


def gnd_via(ref, dx, dy, w=0.3):
    px, py = pad_of(ref, 'GND')
    poly([(px, py), (px + dx, py + dy)], w, F, 'GND')
    via(px + dx, py + dy, 'GND')


# the monitors' shared signals run along the top on the back, the only tracks there. 3V3 is the lowest so the
# decoupling caps can reach it from below without crossing the others
F, B = pcbnew.F_Cu, pcbnew.B_Cu
LINE = {'BP_ALERT_N': Y0 + 5.6, 'BP_SDA': Y0 + 6.4, 'BP_SCL': Y0 + 7.2, '+3V3': Y0 + 8.0}
TAP0 = {}                                     # leftmost tap of each back line
XR = XS + (SLOTS - 1) * PITCH + 5.08          # last pin column
RISER = {'BP_ALERT_N': XR + 8.4, 'BP_SDA': XR + 9.2, 'BP_SCL': XR + 10.0}
X33 = X0 + 36.5                               # 3V3 spine at the left


def wire_monitor(i):
    m_ = mon[i]
    x = m_['x']
    u, sh = fps[m_['ina']], fps[m_['shunt']]
    pn = lambda k: (pos(u, str(k)), short(pin_net[(m_['ina'], str(k))]))
    lefts = sorted((pn(k) for k in range(1, 11) if pos(u, str(k))[0] < x), key=lambda q: q[0][1])
    rights = sorted((pn(k) for k in range(1, 11) if pos(u, str(k))[0] > x), key=lambda q: q[0][1])
    # left pins leave to the left and turn up; the lower the pin, the further out it turns, so nothing crosses
    for k, ((px, py), n) in enumerate(lefts):
        xk = x - 3.4 - 0.8 * k
        if n == 'GND':
            yv = Y0 + 10.6 - 0.7 * k
            poly([(px, py), (xk, py), (xk, yv)], 0.2, F, n)
            via(xk, yv, n)
        else:
            poly([(px, py), (xk, py), (xk, LINE[n])], 0.2, F, n)
            via(xk, LINE[n], n)
            TAP0.setdefault(n, xk)
            TAP0[n] = min(TAP0[n], xk)
    top = min(sh.Pads(), key=lambda p: p.GetPosition().y)
    bot = max(sh.Pads(), key=lambda p: p.GetPosition().y)
    tx, ty = top.GetPosition().x / MM, top.GetPosition().y / MM
    bx, by = bot.GetPosition().x / MM, bot.GetPosition().y / MM
    s_net = bot.GetNetname()
    # decoupling cap under the ina, bulk cap upright beside the shunt
    turn(m_['dec'], x + 1.0, Y0 + 15.65, (0, 180), '+3V3', +1)
    turn(m_['bulk'], x + 9.3, Y0 + 14.5, (90, 270), 'GND', -1)
    sense = sorted((q for q in rights if q[1] == s_net), key=lambda q: -q[0][1])
    (px, py), _ = sense[0]                                           # vbus / vin-: kelvin to the shunt's slot pad
    # the two sense pins are joined at the pads, then one kelvin line runs to the inner edge of the shunt pad
    poly([(px, py), (bx - 1.6, py), (bx - 1.6, by + 0.3)], 0.2, F, s_net)
    for (qx, qy), _ in sense[1:]:
        poly([(qx, qy), (qx, py)], 0.2, F, s_net)
    for (px, py), n in rights:
        if n == 'VBUS':                                              # vin+: kelvin to the shunt's supply pad
            poly([(px, py), (tx - (py - ty), py)], 0.2, F, n)
            poly([(tx - (py - ty), py), (tx, ty)], 0.5, F, n)
        elif n == 'GND':                                             # under the body to a ground via
            poly([(px, py), (x + 0.6, py), (x + 0.6, py - 1.1)], 0.2, F, n)
            via(x + 0.6, py - 1.1, n)
        elif n == '+3V3':                                            # straight down onto the decoupling cap
            dx, dy = pad_of(m_['dec'], '+3V3')
            poly([(dx, dy), (dx, py)], 0.3, F, n)
            poly([(dx, dy), (dx + 1.3, dy)], 0.3, F, n)
            via(dx + 1.3, dy, n)
            poly([(dx + 1.3, dy), (dx + 1.3, LINE['+3V3'])], 0.3, B, n)
            m_['x33'] = dx + 1.3
    gnd_via(m_['dec'], -1.3, 0)
    # power path: rail -> shunt -> slot pins, bulk cap on the slot side
    # full width down to the shunt, necked to the pad for the last stretch
    poly([(tx, ytop), (tx, ty - 1.74)], 2.0, F, 'VBUS')
    poly([(tx, ty - 1.74), (tx, ty)], 1.0, F, 'VBUS')
    c1 = pos(slot[i], 'c1')
    poly([(bx, by), (bx, c1[1]), c1], 1.0, F, s_net)
    sx_, sy_ = pad_of(m_['bulk'], short(s_net))
    poly([(sx_, sy_), (sx_, by), (bx, by)], 0.6, F, s_net)
    gnd_via(m_['bulk'], 0, -1.9, 0.4)
    # the address label stands in for the ina and its cap; shunt and bulk cap keep their references
    ref_at(m_['ina'], x, Y0 + 13.0, show=False)
    ref_at(m_['dec'], x, Y0 + 15.65, show=False)
    ref_at(m_['shunt'], x + 6.0, Y0 + 13.0, 90)
    ref_at(m_['bulk'], x + 11.0, Y0 + 14.5, 90)


def join_buses():
    # the four back lines; alert / sda / scl come down the right-hand edge on the front to their bus lines
    for n, y in LINE.items():
        if n == '+3V3':
            poly([(X33, y), (mon[SLOTS - 1]['x33'], y)], 0.4, B, n)
            continue
        # past the last slot the lines step down 3 mm to clear the corner hole
        poly([(TAP0[n], y), (XR + 3.0, y), (XR + 6.0, y + 3.0), (RISER[n], y + 3.0)], 0.25, B, n)
        via(RISER[n], y + 3.0, n)
        poly([(RISER[n], y + 3.0), (RISER[n], y_of[n]), (x_end[n], y_of[n])], 0.25, F, n)


def terminate():
    # 120R behind a solder jumper at each physical end of the can and rs-485 pairs, laid out as a u between
    # the two bus lines so the stub is a few millimetres
    for ref in sorted((r_ for r_ in left if r_.startswith('JP')), key=num):
        t_ = [n for n in (other(ref, '1'), other(ref, '2')) if 'TERM' in n][0]
        p = [n for n in (other(ref, '1'), other(ref, '2')) if n != t_][0]
        res = [r_ for r_ in left if r_.startswith('R') and t_ in (other(r_, '1'), other(r_, '2'))][0]
        q = [n for n in (other(res, '1'), other(res, '2')) if n != t_][0]
        s = -1 if t_.endswith('_A') else 1
        cx = XS - 9.0 if s < 0 else XR + 5.2
        turn(ref, cx, y_of[p], (0, 180), p, -s)
        turn(res, cx, y_of[q], (0, 180), q, -s)
        poly([pad_of(ref, p), ((x_start if s < 0 else x_end)[p], y_of[p])], 0.3, F, p)
        poly([pad_of(res, q), ((x_start if s < 0 else x_end)[q], y_of[q])], 0.3, F, q)
        a_, c_ = pad_of(ref, t_), pad_of(res, t_)
        # straight from the resistor up to the jumper with a short 45 degree entry
        dx_ = a_[0] - c_[0]
        sg = 1 if c_[1] > a_[1] else -1
        poly([c_, (c_[0], a_[1] + sg * abs(dx_)), a_], 0.5 if 'CAN' in t_ else 0.3, F, full(ref, t_))
        silk(comps[ref][0].replace(' TERM', '').replace(' A', ' TERM').replace(' B', ' TERM'), cx + (0 if s < 0 else 1.4), y_of[p] - 2.4, 0.8)
        ref_at(res, cx, y_of[q] + 1.6)
        ref_at(ref, cx + s * 3.0, y_of[p])


def left_side():
    fuse, bulk, reg = col
    two = lambda pre, a_, z_: [r_ for r_ in left if r_.startswith(pre) and {a_, z_} == {other(r_, '1'), other(r_, '2')}]
    xv, x12, x5 = X0 + 16.0, X0 + 24.5, pos(fps[reg], '3')[0]
    yreg = pos(fps[reg], '1')[1]
    # input: banana socket and barrel jack join on one trunk into the fuse
    vin = full(fuse, 'VIN_RAW')
    f1, f2 = pad_of(fuse, 'VIN_RAW'), pad_of(fuse, 'VBUS')
    for ref in ban + [jack]:
        if any(short(p.GetNetname()) == 'VIN_RAW' for p in fps[ref].Pads()):
            px, py = pad_of(ref, 'VIN_RAW')
            assert py - (xv - px) >= f1[1] - 0.01, ref
            poly([(px, py), (xv, py - (xv - px)), (xv, f1[1]), (f1[0] - 1.3, f1[1])], 2.0, F, vin)
            poly([(f1[0] - 1.3, f1[1]), f1], 1.0, F, vin)
    # VBUS: fuse up to the rail, and down past the bulk cap to the 5 V module
    poly([f2, (f2[0], f2[1] - 3.7)], 1.0, F, 'VBUS')
    poly([(f2[0], f2[1] - 3.7), (f2[0], ytop)], 2.0, F, 'VBUS')
    poly([f2, (f2[0], f2[1] + 2.9)], 1.0, F, 'VBUS')
    poly([(f2[0], f2[1] + 2.9), (f2[0], f2[1] + 4.5), (x12, f2[1] + 4.5 + f2[0] - x12), (x12, yreg)], 1.5, F, 'VBUS')
    c12 = [r_ for r_ in two('C', 'VBUS', 'GND') if 'CP_Radial' not in comps[r_][1]]
    small = sorted(c12, key=lambda r_: '0603' not in comps[r_][1])
    turn(small[0], x12 + 0.775, Y0 + 30.6, (0, 180), 'VBUS', -1)
    gnd_via(small[0], 1.3, 0)
    turn(small[1], x12 + 1.475, Y0 + 32.9, (0, 180), 'VBUS', -1)
    gnd_via(small[1], 1.6, 0, 0.4)
    # +5V: output cap beside the pin, then the trunk steps left to the lane beside the jack, hops under the
    # uplink pairs on the back and runs along the bottom to the bus
    c5v = two('C', '+5V', 'GND')
    big, c_in = [r_ for r_ in c5v if '1206' in comps[r_][1]][0], [r_ for r_ in c5v if '0603' in comps[r_][1]][0]
    c_out = two('C', '+3V3', 'GND')[0]
    turn(big, x5 - 1.475, Y0 + 45.6, (0, 180), '+5V', +1)
    gnd_via(big, -1.6, 0, 0.4)
    yk = Y0 + 47.0
    y5, y5c = pos(slot[0], 'a30')[1] - 1.27, pos(slot[0], 'c30')[1] + 1.27
    poly([(x5, yreg), (x5, yk), (X5L, yk + x5 - X5L), (X5L, HOP[0])], 0.8, F, '+5V')
    # two pieces so the tee at the bus end keeps its corner point
    poly([(X5L, HOP[1]), (X5L, YT), (XS - 4.0, YT), (XS - 4.0, y5c)], 0.8, F, '+5V')
    poly([(XS - 4.0, y5c), (XS - 4.0, y5)], 0.8, F, '+5V')
    poly([(X5L, HOP[0]), (X5L, HOP[1])], 0.8, B, '+5V')
    poly([(X3L, HOP[0]), (X3L, HOP[1])], 0.4, B, '+3V3')
    for y in HOP:
        via(X5L, y, '+5V', 1.0, 0.5)
        via(X3L, y, '+3V3')
    # between the pin rows only the bus line width fits
    poly([(XS - 4.0, y5), (XS, y5)], 0.3, F, '+5V')
    poly([(XS - 4.0, y5c), (XS + 5.08, y5c)], 0.3, F, '+5V')
    # +3V3 regulator on the bottom trunk: input pins down onto the trunk, output up and left to the lane
    u2 = [r_ for r_ in left if 'AP2112' in comps[r_][0]][0]
    y3 = Y3
    for rot in (0, 90, 180, 270):
        place(u2, X3B + 0.95, y3 + 1.1375, rot)
        if pos(fps[u2], '5')[0] < X3B + 0.5 and pos(fps[u2], '5')[1] < y3 + 0.5 < pos(fps[u2], '1')[1]:
            break
    else:
        raise SystemExit('cannot orient ' + u2)
    for pin in ('1', '3'):
        px, py = pos(fps[u2], pin)
        poly([(px, py), (px, YT)], 0.4, F, '+5V')
    px, py = pos(fps[u2], '2')
    poly([(px, py), (px, y3 + 1.1375)], 0.25, F, 'GND')
    via(px, y3 + 1.1375, 'GND', 0.5, 0.3)
    ref_at(u2, X3B + 3.6, y3 + 1.1375)
    turn(c_in, X3B - 2.0, YT + 0.775, (90, 270), '+5V', -1)
    gnd_via(c_in, 0, 1.2)
    turn(c_out, X3B - 2.0, y3 - 0.775, (90, 270), '+3V3', +1)
    gnd_via(c_out, 0, -1.2)
    # +3V3: lane up past the jack, then beside the trunk to the spine and the monitor line
    poly([(X3B, y3), (X3L, y3), (X3L, HOP[1])], 0.4, F, '+3V3')
    s3 = x5 + yk + (X3L - X5L) * 2 ** 0.5                 # x + y along the diagonal, one lane pitch off the trunk
    poly([(X3L, HOP[0]), (X3L, s3 - X3L), (X33, s3 - X33), (X33, LINE['+3V3'])], 0.4, F, '+3V3')
    via(X33, LINE['+3V3'], '+3V3')
    # rs-485 idle bias at the left end: A up to 3V3, B down to ground
    ya, yb = y_of['BP_RS485_A'], y_of['BP_RS485_B']
    ru, rd = two('R', '+3V3', 'BP_RS485_A')[0], two('R', 'BP_RS485_B', 'GND')[0]
    turn(ru, XS - 6.0, ya - 1.5, (90, 270), 'BP_RS485_A', +1)
    turn(rd, XS - 6.0, yb + 1.5, (90, 270), 'BP_RS485_B', -1)
    poly([pad_of(ru, 'BP_RS485_A'), (XS - 6.0, ya)], 0.3, F, 'BP_RS485_A')  # lands on the termination's line
    poly([pad_of(rd, 'BP_RS485_B'), (XS - 6.0, yb)], 0.3, F, 'BP_RS485_B')
    gnd_via(rd, -1.4, 0)
    qx, qy = pad_of(ru, '+3V3')
    poly([(X3B, y3), (X3B, qy + 1.3), (X3B + 1.3, qy), (qx, qy)], 0.4, F, '+3V3')
    # status leds: one resistor + led chain per rail, in a row right of the bulk cap. +5V comes up from the
    # module, +3V3 off the spine, +12V down from the top rail
    yr = Y0 + 20.0
    for rail, cx in (('+5V', X0 + 34.9), ('+3V3', X0 + 38.5), ('VBUS', X0 + 41.5)):
        ln = 'LED_' + rail.strip('+')
        res, led = two('R', rail, ln)[0], two('D', ln, 'GND')[0]
        turn(res, cx, yr, (90, 270), rail, -1)
        turn(led, cx, yr + 3.5, (90, 270), 'GND', +1)
        rx, ry = pad_of(res, rail)
        if rail == 'VBUS':
            poly([(rx, ytop), (rx, ry)], 0.4, F, rail)
        elif rail == '+5V':
            poly([(x5, yreg), (rx - 1.3, yreg), (rx - 1.3, ry - 1.3), (rx, ry)], 0.4, F, rail)
        else:
            poly([(X33, ry - (rx - X33)), (rx, ry)], 0.4, F, rail)
        poly([pad_of(res, ln), pad_of(led, ln)], 0.3, F, full(res, ln))
        gnd_via(led, 0, 1.3)
        silk(rail.strip('+'), cx, yr + 7.6, 1.0)


def face(ref, x, y, n, dx, dy):
    # place ref so that its pad on net n points along (dx, dy)
    for rot in (0, 90, 180, 270):
        place(ref, x, y, rot)
        px, py = pad_of(ref, n)
        if (px - x) * dx + (py - y) * dy > 0.2:
            ref_at(ref, x, y, show=False)
            return
    raise SystemExit('cannot orient ' + ref)


def eth_switch():
    # placement only: the switch nets are left open for hand routing. drawn here: ground stubs and vias,
    # and the +12V feed of the switch's own 3V3 module
    pair = lambda pre, a_, z_: sorted((r_ for r_ in eth if re.fullmatch(pre + r'\d+', r_) and
                                       {a_, z_} == {other(r_, '1'), other(r_, '2')}), key=num)
    size = lambda ref, s_: s_ in comps[ref][1]
    # uplink jack on the left edge, opening outwards; centre tap parts below it
    jk = [r_ for r_ in eth if 'HR911105A' in comps[r_][0]][0]
    for rot in (0, 90, 180, 270):
        place(jk, PXJ, PYJ, rot)
        if pos(fps[jk], '2')[0] > PXJ + 1 and pos(fps[jk], '3')[1] > PYJ + 1:
            break
    else:
        raise SystemExit('cannot orient ' + jk)
    ref_at(jk, PXJ, PYJ, show=False)
    silk('ETH UPLINK', X0 + 7.5, PYJ - 5.9, 1.2)
    cap = pair('C', 'ETH_CT', 'GND')[0]
    face(cap, X0 + 18.5, PYJ + 15.3, 'GND', 1, 0)
    gnd_via(cap, 1.3, 0)
    face(pair('FB', 'ETH_CT', '+3V3_SW')[0], X0 + 18.5, PYJ + 17.6, 'ETH_CT', -1, 0)
    # 3V3 module for the switch, fed straight down from the +12V rail
    reg = [r_ for r_ in eth if 'R-78E' in comps[r_][0]][0]
    place(reg, XM, YM)
    assert pos(fps[reg], '3')[0] > XM + 5
    poly([(XM, ytop), (XM, YM)], 1.0, F, 'VBUS')
    cin = pair('C', 'VBUS', 'GND')[0]
    turn(cin, XM + 1.475, YM - 10.5, (0, 180), 'VBUS', -1)
    gnd_via(cin, 1.6, 0, 0.4)
    c33 = pair('C', '+3V3_SW', 'GND')
    cout = [r_ for r_ in c33 if size(r_, '1206')][0]
    face(cout, XM + 10.4, YM - 1.5, '+3V3_SW', 0, 1)
    gnd_via(cout, 0, -1.6, 0.4)
    silk('3V3 SW 0.5A', XM + 1.0, YM + 3.6, 1.0)
    # the switch: mdi pins face up, right and down (towards the slots), led and strap pins face left
    sw = [r_ for r_ in eth if comps[r_][0].startswith('IP178')][0]
    place(sw, SWX, SWY, 180)
    ref_at(sw, SWX, SWY, show=False)
    pin = lambda k: pos(fps[sw], str(k))
    assert pin(1)[0] > SWX + 3 and pin(1)[1] > SWY + 3
    silk('ETH SWITCH', SWX + 3.5, SWY - 10.5, 1.2)
    for dx in (-1.4, 0, 1.4):
        for dy in (-1.4, 0, 1.4):
            via(SWX + dx, SWY + dy, 'GND')
    for k in range(1, 69):                                    # grounded pins: stub inwards to the centre pad
        if pin_net[(sw, str(k))] == 'GND':
            px, py = pin(k)
            side = abs(px - SWX) > abs(py - SWY)
            track((px, py), (SWX + (2.0 if px > SWX else -2.0), py) if side else (px, SWY + (2.0 if py > SWY else -2.0)),
                  0.2, F, 'GND')

    def ring(ref, k, n, shift=0.0, r=RING):
        # ref just outside pin k, in line with it (shift: sideways), its pad on net n towards the chip
        px, py = pin(k)
        if abs(px - SWX) > abs(py - SWY):
            ux, uy = (1 if px > SWX else -1), 0
            face(ref, px + ux * r, py + shift, n, -ux, 0)
        else:
            ux, uy = 0, (1 if py > SWY else -1)
            face(ref, px + shift, py + uy * r, n, 0, -uy)
        return ux, uy

    dec = {}
    small = [r_ for r_ in c33 if size(r_, '0402')]
    plan = [(small, '+3V3_SW', ((39, 0.15), (45, 0.0), (56, -0.15), (61, 0.15), (27, 0.25), (3, 0.35), (16, -0.25))),
            (pair('C', 'SW_DVDD', 'GND'), 'SW_DVDD', ((36, -0.2), (54, -0.86))),
            (pair('C', 'SW_AV10', 'GND'), 'SW_AV10', ((21, -0.05), (66, 0.15))),
            (pair('C', 'SW_PLLVCC', 'GND'), 'SW_PLLVCC', ((11, 0.0),))]
    for refs, n, pins in plan:
        assert len(refs) == len(pins), n
        for ref, (k, shift) in zip(refs, pins):
            ux, uy = ring(ref, k, n, shift)
            dec[k] = ref
            if k not in (39, 11):
                gnd_via(ref, ux * 1.0, uy * 1.0)
    # band gap resistor beside the pll capacitor: their ground pads share one via
    rbg = pair('R', 'SW_BGRES', 'GND')[0]
    ring(rbg, 8, 'SW_BGRES', 0.32, RING - 0.03)
    g1, g2 = pad_of(dec[11], 'GND'), pad_of(rbg, 'GND')
    track(g1, g2, 0.3, F, 'GND')
    via(g1[0], (g1[1] + g2[1]) / 2, 'GND')
    face(pair('FB', '+3V3_SW', 'SW_PLLVCC')[0], SWX + 9.2, SWY - 0.2, 'SW_PLLVCC', -1, 0)
    # reset rc at the top left corner; its ground joins the two capacitors below it
    crst = pair('C', 'SW_RESET_N', 'GND')[0]
    face(crst, pin(35)[0] - RING, SWY - 4.55, 'SW_RESET_N', 1, 0)
    face(pair('R', '+3V3_SW', 'SW_RESET_N')[0], pin(35)[0] - RING, SWY - 6.1, 'SW_RESET_N', 1, 0)
    track(pad_of(crst, 'GND'), pad_of(dec[36], 'GND'), 0.3, F, 'GND')
    track(pad_of(dec[36], 'GND'), pad_of(dec[39], 'GND'), 0.3, F, 'GND')
    # crystal above the left end of the top row, load capacitors to its left
    xt = [r_ for r_ in eth if r_.startswith('Y')][0]
    place(xt, SWX - 5.0, SWY - 9.2, 0)
    ref_at(xt, SWX - 5.0, SWY - 9.2, show=False)
    assert pos(fps[xt], '1')[0] < SWX - 5.0 and pos(fps[xt], '1')[1] > SWY - 9.2
    for k, sx_, sy_ in (('2', 1, 1), ('4', -1, -1)):          # can pads: via in the outer corner
        px, py = pos(fps[xt], k)
        via(px + 0.3 * sx_, py + 0.2 * sy_, 'GND', 0.5, 0.3)
    for n, dy in (('SW_XO', -8.3), ('SW_XI', -10.1)):
        c_ = pair('C', n, 'GND')[0]
        face(c_, SWX - 8.6, SWY + dy, n, 1, 0)
        gnd_via(c_, -1.0, 0)
    # mdio pull-up and capacitor at the bottom left corner
    face(pair('R', '+3V3_SW', 'SW_MDIO')[0], SWX - 7.9, SWY + 6.3, 'SW_MDIO', 1, 0)
    cm = pair('C', 'SW_MDIO', 'GND')[0]
    face(cm, SWX - 7.9, SWY + 7.85, 'SW_MDIO', 1, 0)
    gnd_via(cm, 0, 1.2)
    # 1.1 V: output capacitor below pin 55, then the two beads and the 3V3 bulk capacitor in a column
    c1 = pair('C', 'SW_1V1', 'GND')[0]
    face(c1, SWX - 3.3, SWY + 9.9, 'SW_1V1', 1, 0)
    gnd_via(c1, -1.4, 0, 0.4)
    face(pair('FB', 'SW_1V1', 'SW_DVDD')[0], SWX - 3.3, SWY + 12.2, 'SW_1V1', 1, 0)
    face(pair('FB', 'SW_1V1', 'SW_AV10')[0], SWX - 3.3, SWY + 14.25, 'SW_1V1', 1, 0)
    cb = [r_ for r_ in c33 if size(r_, '0805')][0]
    face(cb, SWX - 3.3, SWY + 16.55, 'GND', 1, 0)
    gnd_via(cb, 1.4, 0, 0.4)
    # link leds left of the chip, one row per port in the order of the led pins, power led last
    silk('LINK', XLED + 1.8, YLED - 1.9, 1.0)
    for n in range(1, 10):
        y = YLED + (n - 1) * LPITCH
        a, k = ('SW_LEDA%d' % n, 'SW_LED%d' % n) if n < 9 else ('SW_LED_PWR', 'GND')
        face(pair('D', a, '+3V3_SW')[0], XLED, y, '+3V3_SW', -1, 0)
        res = pair('R', a, k)[0]
        face(res, XLED + 3.55, y, k, 1, 0)
        if n == 9:
            gnd_via(res, 0, 1.3)
        silk(str(n) if n < 9 else 'PWR', XLED + (5.75 if n < 9 else 6.6), y, 0.8)
    # series capacitors: one column between the chip and slot 0, four per card port, ports 2 to 8 from the
    # top. inside a port they follow the order of the pins round the package so nothing crosses on the way
    i = 0
    for n in range(2, 9):
        pins = [k for k in range(1, 69) if short(pin_net[(sw, str(k))]).startswith('SW%d_' % n)
                and 'LED' not in pin_net[(sw, str(k))]]
        assert len(pins) == 4
        y0 = YCC + i * CPITCH + (n - 2) * CGAP
        for k in sorted(pins, key=lambda k: (26 - k) % 68):
            sig = short(pin_net[(sw, str(k))])
            c_ = [r_ for r_ in eth if r_.startswith('C') and sig in (other(r_, '1'), other(r_, '2'))][0]
            face(c_, XCC, YCC + i * CPITCH + (n - 2) * CGAP, sig, -1, 0)
            i += 1
        silk(str(n), XCC - 2.0, y0 + 1.5 * CPITCH, 1.0)
    # the port numbers label the rows: hide the passives' own references in this block
    for r_ in eth:
        if r_[0] in 'CRD' or r_.startswith('FB'):
            q_ = fps[r_].GetPosition()
            ref_at(r_, q_.x / MM, q_.y / MM, show=False)
    lost = [r_ for r_ in eth if abs(fps[r_].GetPosition().x / MM - 10) < 0.01]
    assert not lost, lost


# slot-to-slot buses, all on the front (the back is a solid ground plane). each bussed pin gets one straight
# line in a gap between pin rows and a short stub to the pin in every slot: column a pins use the gap above
# their row (stub goes up), column c pins the gap below (stub goes down), so a stub never crosses another
# line. a gap that holds two lines uses narrower tracks.
routed = set()
gap = {}
for col_ in 'ac':
    for k in range(1, 33):
        pin = '%s%d' % (col_, k)
        ns = {pin_net.get((slot[i].GetReference(), pin)) for i in range(SLOTS)}
        n = ns.pop() if len(ns) == 1 else None
        if not n or n == 'GND' or n.startswith('unconnected'):
            continue
        gap.setdefault(k - 1 if col_ == 'a' else k, []).append((col_, k, n))
y_of, x_start, x_end = {}, {}, {}
bus_ys = []
for g, lines in gap.items():
    for col_, k, n in lines:
        pin = '%s%d' % (col_, k)
        p0, p5 = pos(slot[0], pin), pos(slot[SLOTS - 1], pin)
        mid = p0[1] + (-1.27 if col_ == 'a' else 1.27)
        two = len(lines) == 2
        y = mid + (0.0 if not two else (0.19 if col_ == 'a' else -0.19))
        w = 0.2 if two else 0.3
        track((p0[0], y), (p5[0], y), w, pcbnew.F_Cu, n)
        x_start.setdefault(n, p0[0])
        x_end[n] = p5[0]
        for i in range(SLOTS):
            p = pos(slot[i], pin)
            track((p[0], p[1]), (p[0], y), w, pcbnew.F_Cu, n)
        routed.add(n)
        y_of[n] = y
        bus_ys.append(y)
# each slot's six +12V pins tied together; the main +12V rail along the top feeds every shunt
ytop = Y0 + RAIL + 3.0              # 4 mm rail: about 20 milliohm end to end, sized for the 5 A fuse
track((pos(fps[col[0]], '2')[0], ytop), (XS + (SLOTS - 1) * PITCH + 2.54 + 6.0, ytop), 4.0, pcbnew.F_Cu, 'VBUS')
for i in range(SLOTS):
    s = slot[i]
    n = 'S%d_VBUS' % i
    for c_ in 'abc':
        track(pos(s, c_ + '1'), pos(s, c_ + '2'), 1.0, pcbnew.F_Cu, n)
    track(pos(s, 'a1'), pos(s, 'c1'), 1.0, pcbnew.F_Cu, n)
    wire_monitor(i)
join_buses()


def stitch():
    # ground vias between neighbouring bus lines in every gap between slots: ties the front fill between the
    # lines to the back plane so each line has ground beside it as well as under it
    ys = sorted(set(round(y, 3) for y in bus_ys))
    for i in range(SLOTS - 1):
        x = XS + i * PITCH + 5.08 + (PITCH - 5.08) / 2
        for a_, z_ in zip(ys, ys[1:]):
            if 1.5 < z_ - a_ <= 2.7:
                via(x, (a_ + z_) / 2, 'GND', 0.8, 0.4)


stitch()
terminate()
left_side()
eth_switch()
silk('signalmesh BACKPLANE v1_r1', X0 + 27.0, Y0 + H - 3.0, 1.5)
for ly in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetNet(net('GND'))
    z.SetLayer(ly)
    z.SetZoneName('GND_' + b.GetLayerName(ly))
    # back: solid ground plane (pads joined solid). front: ground fill around the tracks, thermal spokes
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if ly == pcbnew.B_Cu else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetLocalClearance(int(0.3 * MM))
    z.SetMinThickness(int(0.25 * MM))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((X0, Y0), (X0 + W, Y0), (X0 + W, Y0 + H), (X0, Y0 + H)):
        o.Append(int(x * MM), int(y * MM))
    b.Add(z)
# teardrops on every pad and via: the flags are set here and kicad draws the shapes on its next zone refill (B)
for f_ in b.GetFootprints():
    for p_ in f_.Pads():
        p_.SetTeardropsEnabled(True)
for t_ in b.Tracks():
    if t_.GetClass() == 'PCB_VIA':
        t_.SetTeardropsEnabled(True)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(PCB)
# the user's logo footprint, kept as a text block and stamped into the saved board
LOGO = os.path.join(HERE, 'logo_block.txt')
if os.path.exists(LOGO):
    blk = open(LOGO).read().replace('@X@', '%.2f' % LOGO_AT[0]).replace('@Y@', '%.2f' % LOGO_AT[1])
    txt_ = open(PCB).read().rstrip()
    assert txt_.endswith(')')
    open(PCB, 'w').write(txt_[:-1] + blk + '\n)\n')
print('board %.0f x %.0f mm, %d footprints, %d plated holes, bus nets: %d' % (W, H, len(b.GetFootprints()), len(hs), len(routed)))
