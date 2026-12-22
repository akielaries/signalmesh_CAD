import atexit
import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# audio control panel placement from the netlist: front edge (y = H) carries the rotary pots and switches
# (their shafts stick out past it, as on OSC_CTRL), slide pots stand above them in three groups, the cable
# connectors are on the rear edge (y = 0) above their group. writes outline, holes, zones and silkscreen,
# no copper. usage: pcb.py <out.net> <board.kicad_pcb>
NET, PCB = sys.argv[1:3]
MM = 1e6
OX, OY = 20.0, 20.0                     # board origin on the page
H = 100.0                               # depth, rear edge to front edge
V = lambda x, y: pcbnew.VECTOR2I(int(round((x + OX) * MM)), int(round((y + OY) * MM)))
FPDIR = '/usr/share/kicad/footprints/'
LIBDIR = {'AUDIO_CTRL': os.path.join(HERE, '..', 'AUDIO_CTRL.pretty')}
GAP, GROUP_GAP, MARGIN = 0.6, 3.0, 7.6  # between edge parts, between groups, board edge to first part
PITCH = 12.1                            # slide pot pitch, as on OSC_CTRL
SLIDE_Y = 78.0                          # slide pin 1 (bottom end)
ROT_Y, SW_Y = H - 7.7, H - 8.05         # rotary pins / switch centre, as on OSC_CTRL
CONN_Y = 4.7
# groups left to right: (name, title, front edge parts, slide pots, connector, parts beside the connector
# left / right of it)
GROUPS = [
    ('DRV', 'MASTER / DRIVE', ['S1', 'RV2', 'S2'], ['RV1', 'RV3'], 'J1',
     ['F1', 'F2', 'C1', 'C2', 'R1'], ['TP1', 'TP2', 'TP3', 'R2', 'D1']),
    ('FILT', 'FILTER', ['RV4', 'RV5', 'S3', 'S4'], ['RV6', 'RV7', 'RV8'], 'J2',
     ['F3', 'C3', 'R4', 'R5', 'D4', 'D5'], ['TP4', 'TP5', 'R3', 'D2']),
    ('FX', 'FX', ['S5', 'S6', 'RV10', 'S7', 'S8'], ['RV9', 'RV11', 'RV12', 'RV13'], 'J3',
     ['F4', 'C4', 'R7'], ['TP6', 'TP7', 'R6', 'D3']),
]
CONN_TEXT = {'J1': 'J1 DRIVE CTRL > MASTER J119', 'J2': 'J2 FILTER CTRL > FX J125', 'J3': 'J3 FX CTRL > FX J126'}

nets, comps = netlist(NET)
txt = open(NET).read()
info, panel, sheet_ds = {}, {}, {}
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\n\t\t\)', txt, re.S):
    blk = m.group(2)
    sp = re.search(r'\(sheetpath\s*\(names "([^"]*)"\)\s*\(tstamps "([^"]*)"\)', blk)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)
    info[m.group(1)] = (sp.group(2) if sp else '/') + ts[-1]
    p = re.search(r'\(name "Panel"\)\s*"([^"]+)"', blk)
    if p:
        panel[m.group(1)] = p.group(1)
    ds = re.search(r'\(datasheet "([^"]*)"\)', blk)
    sheet_ds[m.group(1)] = ds.group(1) if ds else ''
pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}

# pcbnew rewrites the project file next to the board with its defaults: put back the one that is there
PRO = os.path.splitext(PCB)[0] + '.kicad_pro'
pro = open(PRO, 'rb').read() if os.path.exists(PRO) else None
if pro is not None:
    atexit.register(lambda: open(PRO, 'wb').write(pro))
b = pcbnew.NewBoard(PCB)
b.SetCopperLayerCount(2)
# fine pitch ffc pads share one mask opening
b.GetDesignSettings().m_AllowSoldermaskBridgesInFPs = True
netobj = {}


def net(n):
    if n not in netobj:
        netobj[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(netobj[n])
    return netobj[n]


fps = {}
for ref, (val, fpid) in comps.items():
    lib, name = fpid.split(':', 1)
    f = pcbnew.FootprintLoad(LIBDIR.get(lib, FPDIR + lib + '.pretty'), name)
    f.SetReference(ref)
    f.SetValue(val)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(info[ref]))
    b.Add(f)
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n:
            p.SetNet(net(n))
    # same fields as the schematic symbol, so the parity check sees no difference
    if ref in panel:
        f.SetField('Panel', panel[ref])
        f.GetField('Panel').SetVisible(False)
    if sheet_ds.get(ref):
        f.GetField('Datasheet').SetText(sheet_ds[ref])
    f.GetField('Description').SetText('')
    fps[ref] = f


def snap(v, g=0.05):
    return round(round(v / g) * g, 3)


def place(ref, x, y, rot=0):
    x, y = snap(x), snap(y)
    f = fps[ref]
    f.SetOrientationDegrees(rot)
    f.SetPosition(V(x, y))


def court(ref):
    # courtyard box in board coordinates
    xs, ys = [], []
    for g in fps[ref].GraphicalItems():
        if g.GetLayer() == pcbnew.F_CrtYd:
            r = g.GetBoundingBox()
            xs += [r.GetLeft() / MM - OX, r.GetRight() / MM - OX]
            ys += [r.GetTop() / MM - OY, r.GetBottom() / MM - OY]
    return min(xs), min(ys), max(xs), max(ys)


def silk(text, x, y, size=1.0, angle=0, layer=pcbnew.F_SilkS, just=0, thick=None, bold=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
    t.SetTextThickness(int((thick or size * 0.15) * MM))
    t.SetBold(bold)
    t.SetTextAngleDegrees(angle)
    t.SetHorizJustify({0: pcbnew.GR_TEXT_H_ALIGN_CENTER, -1: pcbnew.GR_TEXT_H_ALIGN_LEFT,
                       1: pcbnew.GR_TEXT_H_ALIGN_RIGHT}[just])
    t.SetPosition(V(x, y))
    b.Add(t)


def line(x0, y0, x1, y1, layer, w=0.15):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(V(x0, y0))
    s.SetEnd(V(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(int(w * MM))
    b.Add(s)


def front_part(ref, x):
    # place an edge part with its courtyard's left side at x, return its right side
    rot, y = (270, ROT_Y) if ref.startswith('RV') else (0, SW_Y)
    place(ref, 0, y, rot)
    x0, _, x1, _ = court(ref)
    place(ref, x - x0, y, rot)
    return x + (x1 - x0)


# front edge row, packed left to right; each group's span sets where its slides and connector go
x = MARGIN
spans = []
for gi, (key, title, front, slides, conn, left, right) in enumerate(GROUPS):
    if gi:
        x += GROUP_GAP - GAP
    x0 = x
    for ref in front:
        x = front_part(ref, x) + GAP
    spans.append((x0, x - GAP))
W = round(x - GAP + MARGIN, 1)

for (key, title, front, slides, conn, left, right), (x0, x1) in zip(GROUPS, spans):
    cx = (x0 + x1) / 2
    # slides centred on the group, pin 3 (top) above pin 1
    sx0 = cx - PITCH * (len(slides) - 1) / 2
    for i, ref in enumerate(slides):
        place(ref, sx0 + PITCH * i - 1.75, SLIDE_Y, 90)
    # connector with its small parts in a row either side
    ccx = cx if key != 'FX' else x0 + 22.0
    place(conn, ccx, CONN_Y, 180)
    c0, _, c1, _ = court(conn)
    for side, refs, edge in ((-1, left, c0), (1, right, c1)):
        px = edge + side * 2.2
        for ref in refs:
            rot = 90 if ref[0] in 'RCFD' else 0
            place(ref, px, CONN_Y - 0.5, rot)
            if ref.startswith('TP'):
                n = pin_net[(ref, '1')]
                silk('GND' if n.endswith('GND') else n[-3:], px, CONN_Y + 1.8, 0.6, thick=0.1)
            px += side * (3.0 if ref.startswith('TP') else 2.4)
    silk(CONN_TEXT[conn], ccx, CONN_Y + 4.2, 0.8, thick=0.12)
    silk(title, cx, 15.2, 2.0, thick=0.3)
    # control labels: under each slide, above each front edge part
    for ref in slides:
        a, _, z, y1 = court(ref)
        silk(panel[ref], (a + z) / 2, y1 + 2.6, 1.2, thick=0.18)
    for ref in front:
        a, y0, z, _ = court(ref)
        lab = panel[ref]
        silk(lab, (a + z) / 2, H - 14.8, 1.0)
        # reference beside the part, clear of the label
        fps[ref].Reference().SetPosition(V(z - 0.6, H - 16.6))
        fps[ref].Reference().SetTextSize(pcbnew.VECTOR2I(int(0.6 * MM), int(0.6 * MM)))
        fps[ref].Reference().SetTextThickness(int(0.1 * MM))
        fps[ref].Reference().SetTextAngleDegrees(0)

# group dividers, and the ground split between the master (GND) and fx (FX_GND) groups
splits = [(spans[i][1] + spans[i + 1][0]) / 2 for i in range(len(spans) - 1)]
for sx in splits:
    line(sx, 13.0, sx, H - 17.0, pcbnew.F_SilkS, 0.15)

# outline and holes
for a, z in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
    line(a[0], a[1], z[0], z[1], pcbnew.Edge_Cuts, 0.05)
for i, (hx, hy) in enumerate(((3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5))):
    place('H%d' % (i + 1), hx, hy)
    fps['H%d' % (i + 1)].Reference().SetPosition(V(hx, hy + (3.6 if hy < H / 2 else -3.6)))

# pours on both sides: GND under the master group, FX_GND under filter and fx, 1 mm apart
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    for n, xa, xb in (('GND', 0.0, splits[0] - 0.5), ('FX_GND', splits[0] + 0.5, W)):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(net(n))
        o = z.Outline()
        o.NewOutline()
        for px, py in ((xa, 0), (xb, 0), (xb, H), (xa, H)):
            o.Append(int((px + OX) * MM), int((py + OY) * MM))
        z.SetLocalClearance(int(0.3 * MM))
        z.SetMinThickness(int(0.25 * MM))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(int(0.3 * MM))
        z.SetThermalReliefSpokeWidth(int(0.4 * MM))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)

def track(n, x0, y0, x1, y1, w=0.25):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(x0, y0))
    t.SetEnd(V(x1, y1))
    t.SetWidth(int(w * MM))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net(n))
    b.Add(t)


def fan(conn):
    # the router cannot leave 0.5 mm pitch pads, so each connector gets a 45 degree fan to a 1.25 mm pitch:
    # outer pins turn first, so neighbouring diagonals stay 0.7 mm apart
    f = fps[conn]
    cx = f.GetPosition().x / MM - OX
    pads = [p for p in f.Pads() if p.GetNumber().isdigit() and not p.GetNetname().startswith('unconnected-')]
    umax = max(abs(p.GetPosition().x / MM - OX - cx) for p in pads)
    py = pads[0].GetPosition().y / MM - OY
    y0 = py + 0.9
    # fan ends on the router's 0.1 mm grid
    yend = math.ceil((y0 + 1.5 * umax + 0.6) * 10) / 10
    for p in pads:
        u = p.GetPosition().x / MM - OX - cx
        ys = y0 + (umax - abs(u))
        xt = round((cx + 2.5 * u) * 10) / 10
        ye = ys + abs(xt - cx - u)
        n = p.GetNetname()
        track(n, cx + u, py, cx + u, ys)
        track(n, cx + u, ys, xt, ye)
        track(n, xt, ye, xt, yend)


for conn in ('J1', 'J2', 'J3'):
    fan(conn)

# board name on the front, as on OSC_CTRL
silk('signalmesh\nAudio Ctrl Board\nv1 rev1 12/21/2026', W - 8.0, 3.2, 1.0, just=1, thick=0.15)
silk('Designed in San Francisco, CA\nby Akiel Aries', W - 8.0, 8.6, 0.6, just=1, thick=0.1)

b.Save(PCB)
print('board %.1f x %.1f mm, %d footprints, ground split at x = %.1f' % (W, H, len(fps), splits[0]))
for ref in sorted(fps, key=lambda r: (re.sub(r'\d', '', r), int(re.sub(r'\D', '', r)))):
    x0, y0, x1, y1 = court(ref)
    if x0 < -0.01 or x1 > W + 0.01 or y0 < -0.01:
        print('  %s courtyard leaves the rear / sides: %.1f %.1f %.1f %.1f' % (ref, x0, y0, x1, y1))
