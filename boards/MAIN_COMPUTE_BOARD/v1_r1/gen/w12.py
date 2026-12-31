import collections
import json
import math
import re
import sys

import pcbnew

# w12.py <board in> <board out> <bans.json> <changes.json> <net regex>
# input power nets: split long tracks into pieces and give each piece the widest width that clears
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
LAD = [int(float(v) * MM) for v in sys.argv[6].split(',')] if len(sys.argv) > 6 else [2000000, 1500000, 1200000, 1000000, 800000, 600000]
PIECE = 2 * MM
changes = []
n = 0
for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    if not NETS.match(nm):
        continue
    L = math.hypot(x1 - x0, y1 - y0)
    np_ = max(1, int(L // PIECE))
    pts = [(x0 + (x1 - x0) * i // np_, y0 + (y1 - y0) * i // np_) for i in range(np_ + 1)]
    ws = []
    for i in range(np_):
        sg = (pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
        pk = '%d,%d,%d,%d,%d' % (sg + (lay,))
        r = room(sg, lay, net)
        nw = w
        if pk not in bans:
            for t in LAD:
                if t > w and t // 2 <= r:
                    nw = t
                    break
        ws.append(nw)
    # no lone fat piece between thinner ones
    for i in range(1, np_ - 1):
        ws[i] = min(ws[i], max(ws[i - 1], ws[i + 1]))
    if all(q == w for q in ws):
        continue
    # merge equal neighbours back into one track
    i = 0
    first = True
    while i < np_:
        j = i
        while j + 1 < np_ and ws[j + 1] == ws[i]:
            j += 1
        if first:
            tr = s
            first = False
        else:
            tr = pcbnew.PCB_TRACK(b)
            tr.SetLayer(lay)
            tr.SetNetCode(net)
            b.Add(tr)
        tr.SetStart(pcbnew.VECTOR2I(pts[i][0], pts[i][1]))
        tr.SetEnd(pcbnew.VECTOR2I(pts[j + 1][0], pts[j + 1][1]))
        tr.SetWidth(ws[i])
        if ws[i] > w:
            n += 1
            for q in range(i, j + 1):
                sg = [pts[q][0], pts[q][1], pts[q + 1][0], pts[q + 1][1]]
                changes.append({'k': '%d,%d,%d,%d,%d' % (tuple(sg) + (lay,)), 'what': 'w', 'net': nm, 'seg': sg})
        i = j + 1
json.dump(changes, open(CHG, 'w'))
pcbnew.SaveBoard(DST, b)
print('widened tracks', n, 'pieces', len(changes))
