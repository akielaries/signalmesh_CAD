import collections
import json
import math
import re
import sys

import pcbnew

# pwrfix.py <board in> <board out> <bans.json> <changes.json>
# power nets: drop tracks buried in their own net's pour, widen the rest as far as clearance allows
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


# buried tracks: need fresh fills
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
changes = []
gone = set()
for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    if not POWER.match(nm) or k in bans:
        continue
    for z in zones:
        if z.GetNetCode() != net or not z.IsOnLayer(lay):
            continue
        poly = z.GetFilledPolysList(lay)
        pts = [pcbnew.VECTOR2I(x0 + (x1 - x0) * i // 4, y0 + (y1 - y0) * i // 4) for i in range(5)]
        if all(poly.Contains(p, -1, w // 2) for p in pts):
            gone.add(k)
            changes.append({'k': k, 'what': 'rm', 'net': nm, 'seg': [x0, y0, x1, y1]})
            break
LAD = [] if __import__('os').environ.get('NOWIDE') else [1000000, 800000, 600000, 500000, 400000, 300000, 250000, 200000]
wide = collections.Counter()
neww = {}
for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    if k in gone or k in bans or not POWER.match(nm) or nm.startswith('GND'):
        continue
    if inside((x0 + x1) // 2, (y0 + y1) // 2):
        continue
    cap = 800000 if HEAVY.match(nm) else 500000
    r = room((x0, y0, x1, y1), lay, net)
    for t in LAD:
        if t <= cap and t > w and t // 2 <= r:
            neww[k] = t
            break
# one width per run: segments chained through plain two-way joints share the tightest width
ends = collections.defaultdict(list)
for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    if k in gone:
        continue
    ends[(net, lay, x0, y0)].append(k)
    ends[(net, lay, x1, y1)].append(k)
par = {}
def find(a):
    while par.setdefault(a, a) != a:
        par[a] = par[par[a]]
        a = par[a]
    return a
for e, ks in ends.items():
    if len(ks) == 2 and ks[0] in neww and ks[1] in neww:
        par[find(ks[0])] = find(ks[1])
low = {}
for k, t in neww.items():
    r = find(k)
    low[r] = min(low.get(r, t), t)
for k in list(neww):
    neww[k] = low[find(k)]
# short runs do not bulge past the thinner track they continue into
winfo = {k: (w, math.hypot(x1 - x0, y1 - y0)) for s_, k, net, nm, lay, x0, y0, x1, y1, w in info}
rlen = collections.Counter()
for k in neww:
    rlen[find(k)] += winfo[k][1]
cap = {}
for e, ks in ends.items():
    if len(ks) < 2:
        continue
    for k in ks:
        if k in neww and rlen[find(k)] < 3 * MM:
            others = [winfo[o][0] for o in ks if o != k and (o not in neww or find(o) != find(k))]
            if others:
                r = find(k)
                cap[r] = min(cap.get(r, 10 * MM), max(others))
for k in list(neww):
    r = find(k)
    if r in cap:
        neww[k] = min(neww[k], max(cap[r], winfo[k][0]))
for s, k, net, nm, lay, x0, y0, x1, y1, w in info:
    if k in gone:
        b.Remove(s)
    elif neww.get(k, w) > w:
        s.SetWidth(neww[k])
        wide[nm] += 1
        changes.append({'k': k, 'what': 'w', 'net': nm, 'seg': [x0, y0, x1, y1]})
json.dump(changes, open(CHG, 'w'))
pcbnew.SaveBoard(DST, b)
print('removed buried', len(gone), 'widened', sum(wide.values()), wide.most_common(12))
