import collections
import json
import math
import re
import sys

import pcbnew

# stitch.py <board in> <board out> <bans.json> <changes.json>
# ground stitching vias on a grid where both outer pours exist, denser around the regulators
SRC, DST, BANS, CHG = sys.argv[1:5]
MM = 1000000
CL = int(0.15 * MM)
G = 1 * MM
bans = set(json.load(open(BANS)))
b = pcbnew.LoadBoard(SRC)
short = lambda n: n.split('/')[-1]
HEAVY = re.compile(r'^(\+12V|\+5V|\+3V3$|12V_|VBUS|\+1V0$|\+1V35$|\+1V8$)')
POWER = re.compile(r'^(\+|GND|VTT_DDR|VREF|VCAP|VBUS|VCC|12V_|GNDADC)')
tracks = list(b.GetTracks())
segs = [t for t in tracks if t.Type() != pcbnew.PCB_VIA_T]
vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
pads = list(b.GetPads())
zones = [z for z in b.Zones() if not z.GetIsRuleArea()]
cy = []
for r in ('U11', 'U100', 'U21'):
    c = b.FindFootprintByReference(r).GetBoundingBox(False)
    cy.append((c.GetLeft() - MM // 2, c.GetTop() - MM // 2, c.GetRight() + MM // 2, c.GetBottom() + MM // 2))
inside = lambda x, y: any(q[0] <= x <= q[2] and q[1] <= y <= q[3] for q in cy)
key = lambda s: '%d,%d,%d,%d,%d' % (s.GetStart().x, s.GetStart().y, s.GetEnd().x, s.GetEnd().y, s.GetLayer())
info = [(s, key(s), s.GetNetCode(), short(s.GetNetname()), s.GetLayer(), s.GetStart().x, s.GetStart().y, s.GetEnd().x, s.GetEnd().y, s.GetWidth()) for s in segs]


def dps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = 0 if d2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / d2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dss(a, c):
    ax, ay, bx, by = a
    cx, cy_, ex, ey = c
    def side(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    if side(ax, ay, bx, by, cx, cy_) * side(ax, ay, bx, by, ex, ey) < 0 and side(cx, cy_, ex, ey, ax, ay) * side(cx, cy_, ex, ey, bx, by) < 0:
        return 0
    return min(dps(ax, ay, cx, cy_, ex, ey), dps(bx, by, cx, cy_, ex, ey), dps(cx, cy_, ax, ay, bx, by), dps(ex, ey, ax, ay, bx, by))


def drect(px, py, r):
    return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))


def seg_rect(sg, r):
    if drect(sg[0], sg[1], r) == 0 or drect(sg[2], sg[3], r) == 0:
        return 0
    es = [(r[0], r[1], r[2], r[1]), (r[2], r[1], r[2], r[3]), (r[2], r[3], r[0], r[3]), (r[0], r[3], r[0], r[1])]
    return min(dss(sg, e) for e in es)


grid = collections.defaultdict(list)


def put(o, x0, y0, x1, y1):
    for gx in range(min(x0, x1) // G - 1, max(x0, x1) // G + 2):
        for gy in range(min(y0, y1) // G - 1, max(y0, y1) // G + 2):
            grid[(gx, gy)].append(o)


for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    put(('s', net, lay, (x0, y0, x1, y1), w // 2), x0, y0, x1, y1)
for v in vias:
    p = v.GetPosition()
    put(('v', v.GetNetCode(), None, (p.x, p.y), v.GetWidth(pcbnew.F_Cu) // 2), p.x, p.y, p.x, p.y)
for p in pads:
    bb = p.GetBoundingBox()
    lay = None if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else p.GetParentFootprint().GetLayer()
    put(('p', p.GetNetCode(), lay, (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()), 0), bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())


def room(sg, layer, net):
    # largest half width that keeps clearance to other nets
    best = 10 * MM
    seen = set()
    for gx in range(min(sg[0], sg[2]) // G - 2, max(sg[0], sg[2]) // G + 3):
        for gy in range(min(sg[1], sg[3]) // G - 2, max(sg[1], sg[3]) // G + 3):
            for o in grid.get((gx, gy), ()):
                if id(o) in seen or o[1] == net:
                    continue
                seen.add(id(o))
                k, n, lay, g, hw = o
                if k == 's':
                    if lay != layer:
                        continue
                    d = dss(sg, g) - hw
                elif k == 'v':
                    d = dps(g[0], g[1], *sg) - hw
                else:
                    if lay is not None and lay != layer:
                        continue
                    d = seg_rect(sg, g)
                best = min(best, d - CL)
    return best


SIG = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In5_Cu, pcbnew.B_Cu]
RAD, DRILL = 225000, 200000
gnd = b.FindNet('GND').GetNetCode()
zf = next(z for z in zones if z.GetZoneName() == 'GND_F')
zb = next(z for z in zones if z.GetZoneName() == 'GND_B')
other = [z for z in zones if z.GetNetCode() != gnd and (z.IsOnLayer(pcbnew.In2_Cu) or z.IsOnLayer(pcbnew.In5_Cu) or z.IsOnLayer(pcbnew.F_Cu) or z.IsOnLayer(pcbnew.B_Cu))]
obb = [z.GetBoundingBox() for z in other if z.GetBoundingBox().GetWidth() < 40 * MM]
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pf = zf.GetFilledPolysList(pcbnew.F_Cu)
pb = zb.GetFilledPolysList(pcbnew.B_Cu)
edge = b.GetBoardEdgesBoundingBox()
pts = []
step = 5 * MM
for x in range(edge.GetLeft() + 3 * MM, edge.GetRight() - 2 * MM, step):
    for y in range(edge.GetTop() + 3 * MM, edge.GetBottom() - 2 * MM, step):
        pts.append((x, y))
for bx in ((86, 98, 106, 122), (80, 132, 94, 144)):
    for x in range(bx[0] * MM, bx[2] * MM, 2 * MM):
        for y in range(bx[1] * MM, bx[3] * MM, 2 * MM):
            pts.append((x + MM // 2, y + MM // 2))
have = [(v.GetPosition().x, v.GetPosition().y) for v in vias if v.GetNetCode() == gnd]
changes = []
for x, y in pts:
    k = '%d,%d,%d,%d,0' % (x, y, x, y)
    if k in bans:
        continue
    p = pcbnew.VECTOR2I(x, y)
    m = RAD + 150000
    ring = [p] + [pcbnew.VECTOR2I(x + dx * m, y + dy * m) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))]
    if not all(pf.Contains(q, -1, 0) and pb.Contains(q, -1, 0) for q in ring):
        continue
    if any(bb.Contains(p) for bb in obb):
        continue
    if any(math.hypot(x - a, y - c) < 1200000 for a, c in have):
        continue
    if any(room((x, y, x, y), l, gnd) < RAD + 150000 for l in SIG):
        continue
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(p)
    v.SetWidth(pcbnew.F_Cu, 2 * RAD)
    v.SetDrill(DRILL)
    v.SetNetCode(gnd)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    b.Add(v)
    have.append((x, y))
    put(('v', gnd, None, (x, y), RAD), x, y, x, y)
    changes.append({'k': k, 'what': 'v', 'net': 'GND', 'seg': [x, y, x, y]})
json.dump(changes, open(CHG, 'w'))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(DST, b)
print('stitch vias added', len(changes), 'of', len(pts), 'grid points')
