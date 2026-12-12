import sys, pcbnew
# v2 panel: the four v1 cells become four 100 x 100 mm backplane cards on one panel (3 mm routed slots, tabs at
# the card corners). each cell's parts, pours and text move as a block; every card gets the backplane connector
# and four u.fl (in l/r, out l/r) from the card template.
SRC, DST = sys.argv[1:3]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
jf = [pcbnew.FootprintLoad('/usr/share/kicad/footprints/Connector_DIN.pretty', 'DIN41612_C_3x32_Male_Horizontal_THT') for _ in range(4)]
uf = [pcbnew.FootprintLoad('/usr/share/kicad/footprints/Connector_Coaxial.pretty', 'U.FL_Hirose_U.FL-R-SMT-1_Vertical') for _ in range(16)]
b = pcbnew.LoadBoard(SRC)
CARD, GAP, O = 100.0, 3.0, 10.0
# v1 quadrant -> (name, card column, card row); v1 split at x = 80, y = 70
CELLS = {(0, 0): ('DRIVE', 0, 0), (1, 0): ('FILTER', 1, 0), (0, 1): ('MASTER', 0, 1), (1, 1): ('CHORUS', 1, 1)}
quad = lambda x, y: (0 if x < 80 else 1, 0 if y < 70 else 1)
def shift(q):
    name, cx, cy = CELLS[q]
    ox, oy = O + cx * (CARD + GAP), O + cy * (CARD + GAP)
    vx0, vy0 = (10 if q[0] == 0 else 80), (10 if q[1] == 0 else 70)
    vh = 60 if q[1] == 0 else 75
    return ox + 8.0 - vx0, oy + (CARD - vh) / 2 - vy0
moved = {}
for f in b.GetFootprints():
    q = quad(f.GetPosition().x / MM, f.GetPosition().y / MM); dx, dy = shift(q)
    f.SetPosition(V(f.GetPosition().x / MM + dx, f.GetPosition().y / MM + dy)); moved[q] = moved.get(q, 0) + 1
for d in b.GetDrawings():
    p = d.GetPosition(); dx, dy = shift(quad(p.x / MM, p.y / MM)); d.Move(V(dx, dy))
zs = b.Zones()
for i in range(len(zs)):
    c = zs[i].GetBoundingBox().GetCenter(); dx, dy = shift(quad(c.x / MM, c.y / MM)); zs[i].Move(V(dx, dy))
def rect(x0, y0, x1, y1):
    r = pcbnew.PCB_SHAPE(b); r.SetShape(pcbnew.SHAPE_T_RECT); r.SetStart(V(x0, y0)); r.SetEnd(V(x1, y1)); r.SetLayer(pcbnew.Edge_Cuts); r.SetWidth(int(0.1 * MM)); b.Add(r)
P = 2 * CARD + GAP
rect(O, O, O + P, O + P)
m = O + CARD            # start of the slot between the cards
for a0 in (O, O + CARD + GAP):                       # along each card edge: slot between two 6 mm corner tabs
    rect(m, a0 + 6.0, m + GAP, a0 + CARD - 6.0)      # vertical slot piece
    rect(a0 + 6.0, m, a0 + CARD - 6.0, m + GAP)      # horizontal slot piece
gnd = b.FindNet('GND')
def net(n):
    ni = b.FindNet(n)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni)
    return ni
BUS = {'c5': 'BP_CANH', 'c6': 'BP_CANL', 'a15': 'BP_RESET_N', 'c15': 'BP_ALERT_N', 'a17': 'BP_SYNC_CLK', 'c17': 'BP_SYNC',
       'a19': 'BP_LINK0', 'c19': 'BP_LINK1', 'a21': 'BP_LINK2', 'a23': 'BP_RS485_A', 'c23': 'BP_RS485_B', 'a25': 'BP_SDA',
       'c25': 'BP_SCL', 'a27': 'BP_SA0', 'c27': 'BP_SA1', 'a29': 'BP_SA2', 'a28': '-12V', 'c28': '-12V', 'a30': '+5V_BP', 'c30': '+5V_BP'}
for r in 'abc':
    for k in (1, 2): BUS['%s%d' % (r, k)] = '+12V_BP'
    for k in (3, 32): BUS['%s%d' % (r, k)] = 'GND'
for k in range(4, 32, 2): BUS['b%d' % k] = 'GND'
k = 0
for q, (name, cx, cy) in sorted(CELLS.items(), key=lambda kv: (kv[1][2], kv[1][1])):
    ox, oy = O + cx * (CARD + GAP), O + cy * (CARD + GAP)
    j = jf[k]; j.SetReference('J%d' % (101 + k)); j.SetValue('BACKPLANE %s' % name); j.SetOrientationDegrees(270)
    a1 = [p.GetPosition() for p in j.Pads() if p.GetNumber() == 'a1'][0]
    j.SetPosition(V(j.GetPosition().x / MM + ox + CARD - 12.3 - a1.x / MM, j.GetPosition().y / MM + oy + 10.6 - a1.y / MM))
    for p in j.Pads():
        n = BUS.get(p.GetNumber())
        if n: p.SetNet(net(n))
    b.Add(j)
    for m_, (lab, y) in enumerate((('IN_L', 12), ('IN_R', 22), ('OUT_L', 78), ('OUT_R', 88))):
        u = uf[4 * k + m_]; u.SetReference('J%d' % (111 + 10 * k + m_)); u.SetValue('%s %s' % (name, lab.replace('_', ' ')))
        u.SetPosition(V(ox + 4.0, oy + y)); b.Add(u)
        for p in u.Pads(): p.SetNet(net('%s_%s' % (name, lab)) if p.GetNumber() == '1' else gnd)
    t = pcbnew.PCB_TEXT(b); t.SetText(name); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(ox + 50, oy + 4)); t.SetTextSize(pcbnew.VECTOR2I(int(2 * MM), int(2 * MM))); b.Add(t)
    k += 1
b.Save(DST)
print('moved parts per v1 cell:', {CELLS[q][0]: n for q, n in moved.items()}, '; panel %.0f x %.0f mm' % (P, P))
