import collections
import json
import math
import re
import sys

import pcbnew

# viaoff.py <board in> <board out> <bans.json> <moves.json> [ref regex]
# move vias out of smd pads of two-pad parts: via beside the pad, short stub on the pad layer
SRC, DST, BANS, MOVES = sys.argv[1:5]
REFRE = re.compile(sys.argv[5] if len(sys.argv) > 5 else r'^(C|R|L|FB|D|F|JP)\d+$')
MM = 1000000
CL = int(0.14 * MM)
G = 1 * MM
bans = json.load(open(BANS))
b = pcbnew.LoadBoard(SRC)
tracks = list(b.GetTracks())
vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
segs = [t for t in tracks if t.Type() != pcbnew.PCB_VIA_T]
culayers = [l for l in b.GetEnabledLayers().CuStack()]


def dps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = 0 if d2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / d2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dss(a, c):
    # distance between two segments (crossing counts as zero)
    ax, ay, bx, by = a
    cx, cy, ex, ey = c
    def side(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    if side(ax, ay, bx, by, cx, cy) * side(ax, ay, bx, by, ex, ey) < 0 and side(cx, cy, ex, ey, ax, ay) * side(cx, cy, ex, ey, bx, by) < 0:
        return 0
    return min(dps(ax, ay, cx, cy, ex, ey), dps(bx, by, cx, cy, ex, ey), dps(cx, cy, ax, ay, bx, by), dps(ex, ey, ax, ay, bx, by))


# obstacles: (kind, net, layer or None for all, geometry, half width)
grid = collections.defaultdict(list)


def put(o, x0, y0, x1, y1):
    for gx in range(min(x0, x1) // G - 1, max(x0, x1) // G + 2):
        for gy in range(min(y0, y1) // G - 1, max(y0, y1) // G + 2):
            grid[(gx, gy)].append(o)


def near(x0, y0, x1, y1):
    seen = set()
    for gx in range(min(x0, x1) // G - 1, max(x0, x1) // G + 2):
        for gy in range(min(y0, y1) // G - 1, max(y0, y1) // G + 2):
            for o in grid.get((gx, gy), ()):
                if id(o) not in seen:
                    seen.add(id(o))
                    yield o


for s in segs:
    a, e = s.GetStart(), s.GetEnd()
    put(('s', s.GetNetCode(), s.GetLayer(), (a.x, a.y, e.x, e.y), s.GetWidth() // 2), a.x, a.y, e.x, e.y)
for v in vias:
    p = v.GetPosition()
    put(('v', v.GetNetCode(), None, (p.x, p.y), v.GetWidth(pcbnew.F_Cu) // 2), p.x, p.y, p.x, p.y)
allpads = list(b.GetPads())
for p in allpads:
    bb = p.GetBoundingBox()
    th = p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
    lay = None if th else p.GetParentFootprint().GetLayer()
    put(('p', p.GetNetCode(), lay, (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()), id(p)), bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())


def drect(px, py, r):
    dx = max(r[0] - px, 0, px - r[2])
    dy = max(r[1] - py, 0, py - r[3])
    return math.hypot(dx, dy)


def seg_rect(sg, r):
    if drect(sg[0], sg[1], r) == 0 or drect(sg[2], sg[3], r) == 0:
        return 0
    es = [(r[0], r[1], r[2], r[1]), (r[2], r[1], r[2], r[3]), (r[2], r[3], r[0], r[3]), (r[0], r[3], r[0], r[1])]
    return min(dss(sg, e) for e in es)


def via_ok(x, y, rad, net, skip):
    for o in near(x - MM, y - MM, x + MM, y + MM):
        k, n, lay, g, hw = o
        if k == 's':
            if n != net and dps(x, y, *g) < rad + hw + CL:
                return False
        elif k == 'v':
            if g == skip:
                continue
            d = math.hypot(x - g[0], y - g[1])
            if d < (rad + hw + CL if n != net else int(0.42 * MM)):
                return False
        else:
            if lay is not None and lay not in (pcbnew.F_Cu, pcbnew.B_Cu):
                continue
            if drect(x, y, g) < rad + (CL if n != net else int(0.06 * MM)):
                return False
    return True


def seg_ok(sg, hw0, layer, net, ownpad):
    for o in near(sg[0], sg[1], sg[2], sg[3]):
        k, n, lay, g, hw = o
        if n == net:
            continue
        if k == 's':
            if lay == layer and dss(sg, g) < hw0 + hw + CL:
                return False
        elif k == 'v':
            if dps(g[0], g[1], *sg) < hw0 + hw + CL:
                return False
        else:
            if (lay is None or lay == layer) and seg_rect(sg, g) < hw0 + CL:
                return False
    return True


moves = []
POUR = bool(__import__('os').environ.get('GNDPOUR'))
gz = {l: [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == 'GND' and z.IsOnLayer(l)] for l in (pcbnew.F_Cu, pcbnew.B_Cu)}
skipped = collections.Counter()
for v in vias:
    pos = v.GetPosition()
    hit = None
    for o in near(pos.x, pos.y, pos.x, pos.y):
        if o[0] == 'p' and o[2] is not None and o[3][0] <= pos.x <= o[3][2] and o[3][1] <= pos.y <= o[3][3]:
            hit = o
            break
    if not hit:
        continue
    pad = next(p for p in allpads if id(p) == hit[4])
    if not pad.HitTest(pos):
        continue
    fp = pad.GetParentFootprint()
    ref = fp.GetReference()
    if not REFRE.match(ref) or len(list(fp.Pads())) != 2:
        skipped['other part'] += 1
        continue
    if pad.GetNetCode() != v.GetNetCode():
        skipped['net differs'] += 1
        continue
    net = v.GetNetCode()
    rad = v.GetWidth(pcbnew.F_Cu) // 2
    pc = pad.GetPosition()
    r = hit[3]
    hx, hy = (r[2] - r[0]) / 2, (r[3] - r[1]) / 2
    other = [q for q in fp.Pads() if id(q) != id(pad) and q.GetNumber() != pad.GetNumber()]
    ox, oy = (other[0].GetPosition().x - pc.x, other[0].GetPosition().y - pc.y) if other else (0, 0)
    # outward along the part axis first, then sideways, then outward diagonals
    ux, uy = (-1 if ox > 0 else 1, 0) if abs(ox) >= abs(oy) else (0, -1 if oy > 0 else 1)
    dirs = [(ux, uy), (-uy, ux), (uy, -ux), (ux - uy, uy + ux), (ux + uy, uy - ux)]
    layer = fp.GetLayer()
    power = bool(re.match(r'^(GND|\+|V)', v.GetNetname().split('/')[-1]))
    sw = int((0.25 if power else 0.137) * MM)
    sw = min(sw, int(2 * min(hx, hy)))
    # tracks on other layers that end on the via
    ends = [s for s in segs if s.GetNetCode() == net and s.GetLayer() != layer and (s.GetStart() == pos or s.GetEnd() == pos)]
    key = '%d,%d' % (pos.x, pos.y)
    ban = bans.get(key, 0)
    done = False
    inpour = POUR and v.GetNetname() == 'GND'
    for dx, dy, ext in [(d[0], d[1], e) for e in ((0, 0.3, 0.6, 1.0, 1.5) if inpour else (0, 0.3, 0.6)) for d in dirs]:
        n = math.hypot(dx, dy)
        t = min(hx / abs(dx) if dx else 1e18, hy / abs(dy) if dy else 1e18)
        dist = t * (n if dx and dy else 1) + rad + int((0.1 + ext) * MM)
        if dx and dy:
            # keep 45 degrees: equal steps on both axes
            st = int(dist / n)
            nx, ny = pc.x + dx * st, pc.y + dy * st
        else:
            nx, ny = pc.x + int(dx * dist), pc.y + int(dy * dist)
        if not via_ok(nx, ny, rad, net, (pos.x, pos.y)):
            continue
        stub = (pc.x, pc.y, nx, ny)
        if inpour:
            if not any(z.GetFilledPolysList(layer).Contains(pcbnew.VECTOR2I(nx, ny), -1, rad) for z in gz[layer]):
                continue
        elif not seg_ok(stub, sw // 2, layer, net, hit):
            continue
        # jumper from old via spot to the new one must stay 0/45/90
        jx, jy = nx - pos.x, ny - pos.y
        if ends and not (jx == 0 or jy == 0 or abs(jx) == abs(jy)):
            continue
        if any(not seg_ok((pos.x, pos.y, nx, ny), s.GetWidth() // 2, s.GetLayer(), net, None) for s in ends):
            continue
        if ban > 0:
            ban -= 1
            continue
        v.SetPosition(pcbnew.VECTOR2I(nx, ny))
        new = ([] if inpour else [(layer, sw, stub)]) + [(l, w, (pos.x, pos.y, nx, ny)) for l, w in {(s.GetLayer(), s.GetWidth()) for s in ends}]
        for l, w, sg in new:
            tr = pcbnew.PCB_TRACK(b)
            tr.SetStart(pcbnew.VECTOR2I(sg[0], sg[1]))
            tr.SetEnd(pcbnew.VECTOR2I(sg[2], sg[3]))
            tr.SetWidth(w)
            tr.SetLayer(l)
            tr.SetNetCode(net)
            b.Add(tr)
            put(('s', net, l, sg, w // 2), sg[0], sg[1], sg[2], sg[3])
        put(('v', net, None, (nx, ny), rad), nx, ny, nx, ny)
        moves.append({'ref': ref + '.' + pad.GetNumber(), 'old': [pos.x, pos.y], 'new': [nx, ny], 'net': v.GetNetname()})
        done = True
        break
    if not done:
        skipped['no room'] += 1
json.dump(moves, open(MOVES, 'w'))
pcbnew.SaveBoard(DST, b)
print('moved', len(moves), 'skipped', dict(skipped))
