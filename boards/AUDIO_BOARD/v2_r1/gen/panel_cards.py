import sys

import pcbnew

# v2 panel: the four v1 cells become four 100 x 100 mm backplane cards on one snap-apart panel, perforated the
# way v1 was: 1 mm routed slots along the dividing lines, 6 mm tabs with a row of 0.6 mm mouse-bite holes on a
# 1 mm pitch. each cell's parts, pours and text move as a block; every card gets the backplane connector and
# four u.fl (in l/r, out l/r). the left-hand cards are turned 180 degrees so every backplane connector faces
# the outside of the panel. usage: panel_cards.py <v1 panel without edge cuts> <out.kicad_pcb>
SRC, DST = sys.argv[1:3]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
jf = [pcbnew.FootprintLoad('/usr/share/kicad/footprints/Connector_DIN.pretty', 'DIN41612_C_3x32_Male_Horizontal_THT') for _ in range(4)]
uf = [pcbnew.FootprintLoad('/usr/share/kicad/footprints/Connector_Coaxial.pretty', 'U.FL_Hirose_U.FL-R-SMT-1_Vertical') for _ in range(16)]
b = pcbnew.LoadBoard(SRC)
CARD, GAP, O = 100.0, 1.0, 10.0
GAPX = 3.0        # the vertical slot is wider: the master card's backplane connector faces it
# v1 quadrant -> (name, card column, card row); v1 was split at x = 80, y = 70
CELLS = {(0, 0): ('DRIVE', 0, 0), (1, 0): ('FILTER', 1, 0), (0, 1): ('MASTER', 0, 1), (1, 1): ('CHORUS', 1, 1)}
quad = lambda x, y: (0 if x < 80 else 1, 0 if y < 70 else 1)
origin = lambda q: (O + CELLS[q][1] * (CARD + GAPX), O + CELLS[q][2] * (CARD + GAP))


def shift(q):
    ox, oy = origin(q)
    vx0, vy0 = (10 if q[0] == 0 else 80), (10 if q[1] == 0 else 70)
    vh = 60 if q[1] == 0 else 75
    if CELLS[q][0] == 'MASTER':
        # v1 has the output jacks on the cell's bottom edge: sit the cell on the card's bottom edge, centred;
        # the card's own parts are then turned a quarter turn so the jacks end up on the left (outer) edge
        return ox + (CARD - 70.0) / 2 - vx0, oy + CARD - vh - vy0
    return ox + 8.0 - vx0, oy + (CARD - vh) / 2 - vy0


items = {q: [] for q in CELLS}
for f in b.GetFootprints():
    q = quad(f.GetPosition().x / MM, f.GetPosition().y / MM)
    dx, dy = shift(q)
    f.SetPosition(V(f.GetPosition().x / MM + dx, f.GetPosition().y / MM + dy))
    items[q].append(f)
for d in b.GetDrawings():
    p = d.GetPosition()
    q = quad(p.x / MM, p.y / MM)
    d.Move(V(*shift(q)))
    items[q].append(d)
zs = b.Zones()
for i in range(len(zs)):
    c = zs[i].GetBoundingBox().GetCenter()
    q = quad(c.x / MM, c.y / MM)
    zs[i].Move(V(*shift(q)))
    items[q].append(zs[i])
for q, (name, cx, cy) in CELLS.items():
    if name == 'MASTER':
        ox, oy = origin(q)
        for it in items[q]:
            it.Rotate(V(ox + CARD / 2, oy + CARD / 2), pcbnew.EDA_ANGLE(-90, pcbnew.DEGREES_T))
# each card: its ground pours now cover the whole card (front, back and both inner layers), and its four
# mounting holes go to the corners that are clear of the backplane connector. card-local coordinates here are
# for the standard orientation (connector on the right); the left-hand cards are turned afterwards.
CARD_GND = {}
for q, (name, cx, cy) in CELLS.items():
    ox, oy = origin(q)
    zl = [it for it in items[q] if isinstance(it, pcbnew.ZONE)]
    CARD_GND[q] = zl[0].GetNet()
    for z in zl:
        o = z.Outline()
        o.RemoveAllContours()
        o.NewOutline()
        for x, y in ((0.5, 0.5), (CARD - 0.5, 0.5), (CARD - 0.5, CARD - 0.5), (0.5, CARD - 0.5)):
            o.Append(int((ox + x) * MM), int((oy + y) * MM))
        z.UnHatchBorder()
    for ly in (pcbnew.In1_Cu, pcbnew.In2_Cu):
        z = pcbnew.ZONE(b)
        z.SetNet(CARD_GND[q])
        z.SetLayer(ly)
        z.SetZoneName('%s_GND_%s' % (name, b.GetLayerName(ly)))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        o = z.Outline()
        o.NewOutline()
        for x, y in ((0.5, 0.5), (CARD - 0.5, 0.5), (CARD - 0.5, CARD - 0.5), (0.5, CARD - 0.5)):
            o.Append(int((ox + x) * MM), int((oy + y) * MM))
        b.Add(z)
        items[q].append(z)
    holes = sorted((it for it in items[q] if isinstance(it, pcbnew.FOOTPRINT) and it.GetReference().startswith('H')), key=lambda h: h.GetReference())
    for h, (x, y) in zip(holes, ((4.0, 4.0), (4.0, CARD - 4.0), (73.0, 4.0), (73.0, CARD - 4.0))):
        h.SetPosition(V(ox + x, oy + y))
        for p in h.Pads():
            p.SetNet(CARD_GND[q])
gnd = b.FindNet('GND')


def net(n):
    ni = b.FindNet(n)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, n)
        b.Add(ni)
    return ni


BUS = {'c5': 'BP_CANH', 'c6': 'BP_CANL', 'a15': 'BP_RESET_N', 'c15': 'BP_ALERT_N', 'a17': 'BP_SYNC_CLK', 'c17': 'BP_SYNC',
       'a19': 'BP_LINK0', 'c19': 'BP_LINK1', 'a21': 'BP_LINK2', 'a23': 'BP_RS485_A', 'c23': 'BP_RS485_B', 'a25': 'BP_SDA',
       'c25': 'BP_SCL', 'a27': 'BP_SA0', 'c27': 'BP_SA1', 'a29': 'BP_SA2', 'a30': '+5V_BP', 'c30': '+5V_BP'}
for r in 'abc':
    for k in (1, 2):
        BUS['%s%d' % (r, k)] = '+12V_BP'
    for k in (3, 32):
        BUS['%s%d' % (r, k)] = 'GND'
for k in range(4, 32, 2):
    BUS['b%d' % k] = 'GND'
k = 0
for q, (name, cx, cy) in sorted(CELLS.items(), key=lambda kv: (kv[1][2], kv[1][1])):
    ox, oy = origin(q)
    j = jf[k]
    j.SetReference('J%d' % (101 + k))
    j.SetValue('BACKPLANE %s' % name)
    j.SetOrientationDegrees(270)
    a1 = [p.GetPosition() for p in j.Pads() if p.GetNumber() == 'a1'][0]
    j.SetPosition(V(j.GetPosition().x / MM + ox + CARD - 12.3 - a1.x / MM, j.GetPosition().y / MM + oy + 10.6 - a1.y / MM))
    for p in j.Pads():
        n = BUS.get(p.GetNumber())
        if n:
            # the backplane's ground is this card's ground
            p.SetNet(CARD_GND[q] if n == 'GND' else net(n))
    b.Add(j)
    items[q].append(j)
    for m_, (lab, y) in enumerate((('IN_L', 12), ('IN_R', 22), ('OUT_L', 78), ('OUT_R', 88))):
        u = uf[4 * k + m_]
        u.SetReference('J%d' % (111 + 10 * k + m_))
        u.SetValue('%s %s' % (name, lab.replace('_', ' ')))
        # master: jacks own the front edge, so its u.fl go along the top edge
        u.SetPosition(V(ox + 30.0 + 10.0 * m_, oy + 4.0) if name == 'MASTER' else V(ox + 4.0, oy + y))
        b.Add(u)
        items[q].append(u)
        for p in u.Pads():
            p.SetNet(net('%s_%s' % (name, lab)) if p.GetNumber() == '1' else CARD_GND[q])
    t = pcbnew.PCB_TEXT(b)
    t.SetText(name)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(V(ox + 50, oy + 4))
    t.SetTextSize(pcbnew.VECTOR2I(int(2 * MM), int(2 * MM)))
    b.Add(t)
    items[q].append(t)
    k += 1
# left-hand cards: turn the whole card so its backplane connector is on the outer (left) edge
for q, (name, cx, cy) in CELLS.items():
    if cx == 0 and name != 'MASTER':
        ox, oy = origin(q)
        c = V(ox + CARD / 2, oy + CARD / 2)
        for it in items[q]:
            it.Rotate(c, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))


def rect(x0, y0, x1, y1):
    r = pcbnew.PCB_SHAPE(b)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(V(x0, y0))
    r.SetEnd(V(x1, y1))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(int(0.1 * MM))
    b.Add(r)


def hole(x, y):
    c = pcbnew.PCB_SHAPE(b)
    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(V(x, y))
    c.SetEnd(V(x + 0.3, y))
    c.SetLayer(pcbnew.Edge_Cuts)
    c.SetWidth(int(0.1 * MM))
    b.Add(c)


PX, PY = 2 * CARD + GAPX, 2 * CARD + GAP
rect(O, O, O + PX, O + PY)
mx, my = O + CARD + GAPX / 2, O + CARD + GAP / 2     # centre lines of the vertical and horizontal slots
TABS = (20.0, 50.0, 80.0)                            # tab centres along each card edge
for a0 in (O, O + CARD + GAP):                       # vertical slot, per card row
    edges = [a0 + 0.5] + [v for tc in TABS for v in (a0 + tc - 3.0, a0 + tc + 3.0)] + [a0 + CARD - 0.5]
    for s0, s1 in zip(edges[0::2], edges[1::2]):
        rect(mx - GAPX / 2, s0, mx + GAPX / 2, s1)
    for tc in TABS:
        for k in range(-2, 3):
            for dx in (-1.0, 1.0):
                hole(mx + dx, a0 + tc + k)
for a0 in (O, O + CARD + GAPX):                      # horizontal slot, per card column
    edges = [a0 + 0.5] + [v for tc in TABS for v in (a0 + tc - 3.0, a0 + tc + 3.0)] + [a0 + CARD - 0.5]
    for s0, s1 in zip(edges[0::2], edges[1::2]):
        rect(s0, my - GAP / 2, s1, my + GAP / 2)
    for tc in TABS:
        for k in range(-2, 3):
            hole(a0 + tc + k, my)
P = PX
b.Save(DST)
print('panel %.0f x %.0f mm; cards: %s' % (P, P, ', '.join('%s (%d items)' % (CELLS[q][0], len(v)) for q, v in items.items())))
