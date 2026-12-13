import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# backplane board from the netlist: outline, slot connectors on a 25.4 mm pitch, per-slot monitor parts above
# each slot, power parts at the left, the slot-to-slot bus tracks (a pins on the front, c pins on the back,
# each in the gap above its pin row), ground pours on both layers and slot labels. local connections (power
# parts, monitors, termination) are left as ratsnest. usage: pcb.py <out.net> <board.kicad_pcb>
NET, PCB = sys.argv[1:3]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
FPDIR = '/usr/share/kicad/footprints/'
SLOTS, PITCH = 6, 25.4
X0, Y0 = 30.0, 30.0
XS, YS = X0 + 48.0, Y0 + 26.0         # pin a1 of slot 0
W, H = 48.0 + (SLOTS - 1) * PITCH + 5.08 + 12.0, 26.0 + 31 * 2.54 + 9.0
nets, comps = netlist(NET)
txt = open(NET).read()
info = {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\n\t\t\)', txt, re.S):
    blk = m.group(2)
    sp = re.search(r'\(sheetpath\s*\(names "([^"]*)"\)\s*\(tstamps "([^"]*)"\)', blk)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)
    info[m.group(1)] = (sp.group(1).strip('/') if sp else '', (sp.group(2) if sp else '/') + ts[-1])
pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}

b = pcbnew.NewBoard(PCB)
r = pcbnew.PCB_SHAPE(b)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetStart(V(X0, Y0))
r.SetEnd(V(X0 + W, Y0 + H))
r.SetLayer(pcbnew.Edge_Cuts)
r.SetWidth(int(0.1 * MM))
b.Add(r)
ds = b.GetDesignSettings()
ds.m_MinClearance = int(0.15 * MM)
b.GetAllNetClasses()['Default'].SetClearance(int(0.15 * MM))
netobj = {}


def net(n):
    if n not in netobj:
        netobj[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(netobj[n])
    return netobj[n]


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

pos = lambda f, n: [(p.GetPosition().x / MM, p.GetPosition().y / MM) for p in f.Pads() if p.GetNumber() == n][0]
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
        t = pcbnew.PCB_TEXT(b)
        t.SetText('SLOT%d%s' % (i, ' COMPUTE' if i == 0 else ''))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetPosition(V(XS + i * PITCH + 2.54, Y0 + H - 4.0))
        t.SetTextSize(pcbnew.VECTOR2I(int(1.5 * MM), int(1.5 * MM)))
        b.Add(t)
PADR = max(p.GetSize().x for p in slot[0].Pads()) / 2 / MM
# per-slot parts above the connector; power parts in a grid at the left
left = []
for ref, f in sorted(fps.items()):
    sheet = info[ref][0]
    if comps[ref][0].startswith('SLOT'):
        continue
    if sheet.startswith('SLOT'):
        i = int(sheet[4:])
        x = XS + i * PITCH + 2.54
        if ref.startswith('R'):
            f.SetPosition(V(x, Y0 + 7.0))
        elif ref.startswith('U'):
            f.SetPosition(V(x, Y0 + 15.0))
        elif '10uF' in comps[ref][0]:
            f.SetPosition(V(x + 9.0, Y0 + 12.0))
            f.SetOrientationDegrees(90)
        else:
            f.SetPosition(V(x - 7.0, Y0 + 15.0))
            f.SetOrientationDegrees(90)
    else:
        left.append((ref, f))
big = [x for x in left if x[0][0] in 'JF' and not x[0].startswith('JP') or 'uF 25V' in comps[x[0]][0] or 'R-78E' in comps[x[0]][0]]
small = [x for x in left if x not in big]
for k, (ref, f) in enumerate(sorted(big, key=lambda x: x[0])):
    f.SetPosition(V(X0 + 11.0 + (k % 2) * 20.0, Y0 + 14.0 + (k // 2) * 22.0))
for k, (ref, f) in enumerate(sorted(small, key=lambda x: x[0])):
    f.SetPosition(V(X0 + 5.0 + (k % 6) * 6.6, Y0 + 78.0 + (k // 6) * 6.5))
for k, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4))):
    hfp = pcbnew.FootprintLoad(FPDIR + 'MountingHole.pretty', 'MountingHole_3.2mm_M3')
    hfp.SetReference('H%d' % (k + 1))
    hfp.SetPosition(V(X0 + x, Y0 + y))
    b.Add(hfp)


def track(a, z, w, layer, n):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(*a))
    t.SetEnd(V(*z))
    t.SetWidth(int(w * MM))
    t.SetLayer(layer)
    t.SetNet(net(n))
    b.Add(t)


# slot-to-slot buses: a pin that carries the same net in every slot gets one straight line in the gap above
# its row (front for column a, back for column c) with a short stub down to the pin in each slot
BW = 0.3
routed = set()
for col, layer in (('a', pcbnew.F_Cu), ('c', pcbnew.B_Cu)):
    for k in range(1, 33):
        pin = '%s%d' % (col, k)
        ns = {pin_net.get((slot[i].GetReference(), pin)) for i in range(SLOTS)}
        n = ns.pop() if len(ns) == 1 else None
        if not n or n == 'GND' or n.startswith('unconnected'):
            continue
        p0, p5 = pos(slot[0], pin), pos(slot[SLOTS - 1], pin)
        y = p0[1] - 1.27
        track((p0[0] - 4.0, y), (p5[0], y), BW, layer, n)
        for i in range(SLOTS):
            p = pos(slot[i], pin)
            track((p[0], p[1]), (p[0], y), BW, layer, n)
        routed.add(n)
        # a rail present on both a and c of a row: join the two lines with a via at the left end
        other = pin_net.get((slot[0].GetReference(), ('c' if col == 'a' else 'a') + str(k)))
        if col == 'a' and other == n:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(p0[0] - 4.0, y))
            v.SetWidth(pcbnew.F_Cu, int(0.8 * MM))
            v.SetDrill(int(0.4 * MM))
            v.SetNet(net(n))
            b.Add(v)
# each slot's six +12V pins tied together, and the main +12V rail along the top to every shunt
for i in range(SLOTS):
    s = slot[i]
    n = 'S%d_12V' % i
    for c_ in 'abc':
        track(pos(s, c_ + '1'), pos(s, c_ + '2'), 1.0, pcbnew.F_Cu, n)
    track(pos(s, 'a1'), pos(s, 'c1'), 1.0, pcbnew.F_Cu, n)
ytop = Y0 + 3.0
for i in range(SLOTS):
    sh = [f_ for r_, f_ in fps.items() if r_.startswith('R') and info[r_][0] == 'SLOT%d' % i and '10m' in comps[r_][0]][0]
    for p in sh.Pads():
        px, py = p.GetPosition().x / MM, p.GetPosition().y / MM
        if p.GetNetname() == '+12V':
            track((px, py), (px, ytop), 1.5, pcbnew.F_Cu, '+12V')
        else:
            c1 = pos(slot[i], 'c1')
            xr = max(px, c1[0]) + 3.2
            for a_, z_ in (((px, py), (xr, py)), ((xr, py), (xr, c1[1])), ((xr, c1[1]), c1)):
                track(a_, z_, 1.0, pcbnew.F_Cu, 'S%d_12V' % i)
track((X0 + 30.0, ytop), (XS + (SLOTS - 1) * PITCH + 2.54, ytop), 2.0, pcbnew.F_Cu, '+12V')
for ly in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetNet(net('GND'))
    z.SetLayer(ly)
    z.SetZoneName('GND_' + b.GetLayerName(ly))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetLocalClearance(int(0.3 * MM))
    z.SetMinThickness(int(0.25 * MM))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((X0, Y0), (X0 + W, Y0), (X0 + W, Y0 + H), (X0, Y0 + H)):
        o.Append(int(x * MM), int(y * MM))
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(PCB)
print('board %.0f x %.0f mm, %d footprints, pad radius %.2f, bus nets routed: %s' % (W, H, len(b.GetFootprints()), PADR, ' '.join(sorted(routed))))
