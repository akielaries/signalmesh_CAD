import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# backplane board from the netlist: outline, slot connectors on a 25.4 mm pitch, per-slot monitor parts above
# each slot, power entry and housekeeping parts in tidy rows at the left, the slot-to-slot bus tracks (a pins on
# the front, c pins on the back, each in the gap above its pin row), the +12V feeds, ground pours on both layers,
# plated m3 holes (corners plus a row along the top and bottom edges) and silkscreen labels. local signal
# connections are left as ratsnest. usage: pcb.py <out.net> <board.kicad_pcb>
NET, PCB = sys.argv[1:3]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
FPDIR = '/usr/share/kicad/footprints/'
SLOTS, PITCH = 6, 25.4
X0, Y0 = 30.0, 30.0
RAIL = 8.0                             # strip along the top and bottom edges for the mounting-hole rows
XS, YS = X0 + 48.0, Y0 + RAIL + 26.0   # pin a1 of slot 0
W = 48.0 + (SLOTS - 1) * PITCH + 5.08 + 22.0
H = RAIL + 26.0 + 31 * 2.54 + 9.0 + RAIL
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


def silk(text, x, y, size=1.0, just=None):
    t = pcbnew.PCB_TEXT(b)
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
    f.SetReference(ref)
    f.SetValue(val)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(info[ref][1]))
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n and not n.startswith('unconnected'):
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
        silk('SLOT%d%s' % (i, ' COMPUTE' if i == 0 else ''), XS + i * PITCH + 2.54, YS + 31 * 2.54 + 5.0, 1.5)
# per-slot parts above the connector
left = []
for ref, f in sorted(fps.items()):
    sheet = info[ref][0]
    if comps[ref][0].startswith('SLOT') or ref.startswith('H'):
        continue
    if sheet.startswith('SLOT'):
        i = int(sheet[4:])
        x = XS + i * PITCH + 2.54
        if ref.startswith('R'):
            place(ref, x, Y0 + RAIL + 7.0)
        elif ref.startswith('U'):
            place(ref, x, Y0 + RAIL + 15.0)
            silk(comps[ref][0].split()[-1], x, Y0 + RAIL + 19.5, 0.8)
        elif '10uF' in comps[ref][0]:
            place(ref, x + 9.0, Y0 + RAIL + 12.0, 90)
        else:
            place(ref, x - 7.0, Y0 + RAIL + 15.0, 90)
    else:
        left.append(ref)
# power entry down the left edge: banana sockets, barrel jack; then fuse, bulk cap and the 5 V module in a column
ban = sorted((r_ for r_ in left if 'Banana' in comps[r_][1]), key=num)
for k, ref in enumerate(ban):
    place(ref, X0 + 9.0, Y0 + RAIL + 10.0 + k * 15.0)
    silk(comps[ref][0], X0 + 9.0, Y0 + RAIL + 10.0 + k * 15.0 + 7.3, 1.2)
jack = [r_ for r_ in left if 'BarrelJack' in comps[r_][1]][0]
place(jack, X0 + 10.5, Y0 + RAIL + 62.0)
silk('VIN 9-24V', X0 + 10.0, Y0 + RAIL + 72.5, 1.2)
col = [[r_ for r_ in left if r_.startswith('F')][0], [r_ for r_ in left if 'CP_Radial' in comps[r_][1]][0],
       [r_ for r_ in left if 'R-78E' in comps[r_][0]][0]]
for ref, y, lab in zip(col, (10.0, 24.0, 42.0), ('FUSE 5A', '', '5V 0.5A')):
    place(ref, X0 + 30.0, Y0 + RAIL + y)
    if lab:
        silk(lab, X0 + 30.0, Y0 + RAIL + y + (4.0 if lab.startswith('FUSE') else 7.5), 1.0)
done = set(ban) | {jack} | set(col)
# housekeeping in labelled rows of column pairs: status leds, bus termination, regulator and caps
GX, GY, DX, DY = X0 + 21.0, Y0 + RAIL + 56.0, 5.2, 5.6
row = 0


def pair_rows(title, groups):
    # groups: list of (label, [refs]); four groups per row, each group stacked downwards, label under it
    global row
    silk(title, GX - 2.0, GY + row * DY - 3.2, 0.9, 'left')
    depth = max(len(refs) for _, refs in groups)
    for k, (lab, refs) in enumerate(groups):
        base = row + (k // 4) * (depth + 0.5)
        for m_, ref in enumerate(refs):
            place(ref, GX + (k % 4) * DX, GY + (base + m_) * DY, 0)
            done.add(ref)
        if lab:
            silk(lab, GX + (k % 4) * DX, GY + (base + len(refs)) * DY - 2.7, 0.8)
    row += ((len(groups) + 3) // 4) * (depth + 0.5) + 1.2


def other(ref, pin):
    return short(pin_net.get((ref, pin), ''))


leds = []
for ref in sorted((r_ for r_ in left if r_.startswith('D')), key=num):
    an, ca = other(ref, '2'), other(ref, '1')
    res = [r_ for r_ in left if r_.startswith('R') and an in (other(r_, '1'), other(r_, '2'))][0]
    rail = ca if ca != 'GND' else [n for n in (other(res, '1'), other(res, '2')) if n != an][0]
    leds.append((rail.replace('+', ''), [res, ref]))
pair_rows('STATUS', leds)
term = []
for ref in sorted((r_ for r_ in left if r_.startswith('JP')), key=num):
    t_ = other(ref, '2') if 'TERM' in other(ref, '2') else other(ref, '1')
    res = [r_ for r_ in left if r_.startswith('R') and t_ in (other(r_, '1'), other(r_, '2'))][0]
    term.append((comps[ref][0].replace(' TERM ', ' '), [ref, res]))
pair_rows('TERMINATION 120R (CLOSE JUMPER)', term)
rest = sorted((r_ for r_ in left if r_ not in done), key=lambda r_: (r_[0] != 'U', r_[0], num(r_)))
pair_rows('3V3 REG, CAPS, RS485 BIAS', [('', [r_]) for r_ in rest])
# plated holes: corners, then the top and bottom rows between the slots
hs = sorted((r_ for r_ in fps if r_.startswith('H')), key=num)
spots = [(4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)]
for yy in (4.0, H - 4.0):
    spots += [(48.0 + 2.54 + (i - 0.5) * PITCH, yy) for i in range(SLOTS + 1)]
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
y_of = {}
for g, lines in gap.items():
    for col_, k, n in lines:
        pin = '%s%d' % (col_, k)
        p0, p5 = pos(slot[0], pin), pos(slot[SLOTS - 1], pin)
        mid = p0[1] + (-1.27 if col_ == 'a' else 1.27)
        two = len(lines) == 2
        y = mid + (0.0 if not two else (0.19 if col_ == 'a' else -0.19))
        w = 0.2 if two else 0.3
        track((p0[0] - 4.0, y), (p5[0], y), w, pcbnew.F_Cu, n)
        for i in range(SLOTS):
            p = pos(slot[i], pin)
            track((p[0], p[1]), (p[0], y), w, pcbnew.F_Cu, n)
        routed.add(n)
        if n in y_of:           # the same rail on both columns of a row: join the two lines at the left end
            track((p0[0] - 4.0, y_of[n]), (p0[0] - 4.0, y), 0.3, pcbnew.F_Cu, n)
        y_of[n] = y
# each slot's six +12V pins tied together; the main +12V rail along the top feeds every shunt
ytop = Y0 + RAIL + 2.5
track((X0 + 30.0, ytop), (XS + (SLOTS - 1) * PITCH + 2.54, ytop), 2.0, pcbnew.F_Cu, '+12V')
for i in range(SLOTS):
    s = slot[i]
    n = 'S%d_12V' % i
    for c_ in 'abc':
        track(pos(s, c_ + '1'), pos(s, c_ + '2'), 1.0, pcbnew.F_Cu, n)
    track(pos(s, 'a1'), pos(s, 'c1'), 1.0, pcbnew.F_Cu, n)
    sh = [f_ for r_, f_ in fps.items() if r_.startswith('R') and info[r_][0] == 'SLOT%d' % i and '10m' in comps[r_][0]][0]
    for p in sh.Pads():
        px, py = p.GetPosition().x / MM, p.GetPosition().y / MM
        if p.GetNetname() == '+12V':
            track((px, py), (px, ytop), 1.5, pcbnew.F_Cu, '+12V')
        else:
            c1 = pos(s, 'c1')
            xr = max(px, c1[0]) + 3.2
            for a_, z_ in (((px, py), (xr, py)), ((xr, py), (xr, c1[1])), ((xr, c1[1]), c1)):
                track(a_, z_, 1.0, pcbnew.F_Cu, n)
silk('signalmesh BACKPLANE v1_r1', X0 + W / 2, Y0 + H - RAIL - 1.5, 1.5)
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
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(PCB)
print('board %.0f x %.0f mm, %d footprints, %d plated holes, bus nets: %d' % (W, H, len(b.GetFootprints()), len(hs), len(routed)))
