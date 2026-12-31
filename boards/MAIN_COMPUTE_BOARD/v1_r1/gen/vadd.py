import collections
import json
import math
import re
import sys

import pcbnew

# vadd.py <board in> <board out> <bans.json> <changes.json> <net regex> [extra per via]
# add parallel vias beside the existing ones of high-current nets where both layers have the net's copper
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


NETS = re.compile(sys.argv[5])
EXTRA = int(sys.argv[6]) if len(sys.argv) > 6 else 2
SIG = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In5_Cu, pcbnew.B_Cu]
changes = []
allv = [(v.GetPosition().x, v.GetPosition().y, v.GetNetCode()) for v in vias]
for v in vias:
    nm = short(v.GetNetname())
    if not NETS.match(nm):
        continue
    net = v.GetNetCode()
    p = v.GetPosition()
    rad = v.GetWidth(pcbnew.F_Cu) // 2
    # layers where this via joins a track of at least 0.6 mm
    mine = [(lay, x0, y0, x1, y1, w) for s_, k, n2, nm2, lay, x0, y0, x1, y1, w in info if n2 == net and w >= 600000 and min(math.hypot(x0 - p.x, y0 - p.y), math.hypot(x1 - p.x, y1 - p.y)) < rad]
    lays = {m[0] for m in mine}
    if len(lays) < 2:
        continue
    step = 2 * rad + int(0.3 * MM)
    got = 0
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        if got >= EXTRA:
            break
        n = math.hypot(dx, dy)
        x, y = p.x + int(dx * step / n), p.y + int(dy * step / n)
        k = '%d,%d,%d,%d,0' % (x, y, x, y)
        if k in bans:
            continue
        # inside the net's own copper on every layer it joins
        need = [l for l in lays if not any(m[0] == l and dps(x, y, m[1], m[2], m[3], m[4]) <= m[5] // 2 - rad + int(0.05 * MM) for m in mine)]
        if len(need) == len(lays) or any(room((p.x, p.y, x, y), l, net) < rad for l in need):
            continue
        if any(room((x, y, x, y), l, net) < rad for l in SIG):
            continue
        if any(0 < math.hypot(x - a, y - c) < (2 * rad + int(0.2 * MM)) for a, c, n2 in allv):
            continue
        nv = pcbnew.PCB_VIA(b)
        nv.SetPosition(pcbnew.VECTOR2I(x, y))
        nv.SetWidth(pcbnew.F_Cu, v.GetWidth(pcbnew.F_Cu))
        nv.SetDrill(v.GetDrill())
        nv.SetNetCode(net)
        nv.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(nv)
        for l in need:
            tr = pcbnew.PCB_TRACK(b)
            tr.SetStart(p)
            tr.SetEnd(pcbnew.VECTOR2I(x, y))
            tr.SetWidth(2 * rad)
            tr.SetLayer(l)
            tr.SetNetCode(net)
            b.Add(tr)
        allv.append((x, y, net))
        put(('v', net, None, (x, y), rad), x, y, x, y)
        changes.append({'k': k, 'what': 'v', 'net': nm, 'seg': [x, y, x, y]})
        got += 1
json.dump(changes, open(CHG, 'w'))
pcbnew.SaveBoard(DST, b)
print('added vias', len(changes), collections.Counter(c['net'] for c in changes).most_common())
