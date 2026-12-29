import pcbnew, sys, json, collections, math
# fan.py <in> [out]: dog-bone fan-out for stripped signal balls of U11 and U100
# outer two rings leave on the front without a via; deeper balls get one via on the outward diagonal
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; F = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(F(x), F(y))
G = '/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD/v1_r1/gen/'
strip = set(json.load(open(G + 'strip_nets.json')))
vias = [(mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)), t.GetNetname()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
ftr = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
opads = []
for f in b.GetFootprints():
    if f.GetReference() in ('U11', 'U100'): continue
    for p in f.Pads():
        bb = p.GetBoundingBox(); opads.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()), p.GetNetname()))
def pad_d(px, py, r):
    dx = max(r[0] - px, 0, px - r[2]); dy = max(r[1] - py, 0, py - r[3]); return math.hypot(dx, dy)
def seg_d(px, py, t):
    ax, ay, bx, by = mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y)
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    u = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - u * dx, py - ay - u * dy) - mm(t.GetWidth()) / 2
rep = {}; new = []
for ref, pitch, vd, vh, tw in (('U11', 0.8, 0.4, 0.2, 0.1), ('U100', 1.0, 0.45, 0.2, 0.127)):
    f = b.FindFootprintByReference(ref); pads = [(mm(p.GetPosition().x), mm(p.GetPosition().y), p) for p in f.Pads()]
    xs = [p[0] for p in pads]; ys = [p[1] for p in pads]; x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    occ = {(round(p[0], 2), round(p[1], 2)) for p in pads}
    c = collections.Counter(); taken = []
    todo = []
    for x, y, p in pads:
        if p.GetNetname() not in strip: continue
        ring = round(min(x - x0, x1 - x, y - y0, y1 - y) / pitch) + 1
        if ring <= 2: c['front, ring %d' % ring] += 1; continue
        todo.append((ring, x, y, p))
    for ring, x, y, p in sorted(todo, key=lambda a: -a[0]):
        sx, sy = (1 if x >= cx else -1), (1 if y >= cy else -1)
        # prefer the diagonal that points at the nearest edge side
        order = [(sx, sy), (sx, -sy), (-sx, sy), (-sx, -sy)] if min(x - x0, x1 - x) <= min(y - y0, y1 - y) else [(sx, sy), (-sx, sy), (sx, -sy), (-sx, -sy)]
        for k, (dx, dy) in enumerate(order):
            vx, vy = x + dx * pitch / 2, y + dy * pitch / 2
            if any(math.hypot(vx - a, vy - bb) < (vd + d) / 2 + 0.09 for a, bb, d, n in vias): continue
            if any(math.hypot(vx - a, vy - bb) < vd + 0.09 for a, bb in taken): continue
            if any(t.GetNetname() != p.GetNetname() and seg_d(vx, vy, t) < 0.33 for t in ftr if abs(mm(t.GetStart().x) - vx) < 8 and abs(mm(t.GetStart().y) - vy) < 8): continue
            if any(r[4] != p.GetNetname() and pad_d(vx, vy, r) < vd / 2 + 0.13 for r in opads): continue
            taken.append((vx, vy)); new.append((p.GetNetname(), x, y, vx, vy, vd, vh, tw)); c['via, choice %d' % (k + 1)] += 1; break
        else:
            c['NO SLOT'] += 1; rep.setdefault(ref, []).append((p.GetNumber(), p.GetNetname().split('/')[-1], ring))
    print(ref, 'pitch', pitch, dict(sorted(c.items())))
print('no slot:', rep)
if len(sys.argv) > 2:
    for n, x, y, vx, vy, vd, vh, tw in new:
        ni = b.GetNetsByName()[n]
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(x, y)); t.SetEnd(V(vx, vy)); t.SetWidth(F(tw)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ni); b.Add(t)
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(vx, vy)); v.SetWidth(pcbnew.F_Cu, F(vd)); v.SetDrill(F(vh)); v.SetNet(ni); b.Add(v)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[2], b)
