import collections
import re
import sys
import pcbnew
# silkscreen tidy: (1) test points show one label (the function name); the TPnn reference goes to fab and the
# label is re-placed beside its pad, (2) references that sit on a via, a pad, another part or other text
# are re-placed around their own part; passives that fit nowhere go to fab. usage: silktidy.py <board>
PCB = sys.argv[1]
MM = 1e6
b = pcbnew.LoadBoard(PCB)
edge = b.GetBoardEdgesBoundingBox()
SIDES = {pcbnew.F_SilkS: (pcbnew.F_Cu, pcbnew.F_CrtYd, pcbnew.F_Fab), pcbnew.B_SilkS: (pcbnew.B_Cu, pcbnew.B_CrtYd, pcbnew.B_Fab)}
PASSIVE = re.compile(r'^(C|R|FB|L|D)\d')


def uid(t):
    return t.m_Uuid.AsString()


def box(bb, grow=0.0):
    g = int(grow * MM)
    return (bb.GetLeft() - g, bb.GetTop() - g, bb.GetRight() + g, bb.GetBottom() + g)


def hit(a, c):
    return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


hard = collections.defaultdict(list)     # silk layer -> (box, owner)
vias = []
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p, r = t.GetPosition(), t.GetWidth(pcbnew.F_Cu) // 2
        vias.append((p.x - r, p.y - r, p.x + r, p.y + r))
texts = {}                               # id -> (item, silk layer, owner ref)
for f in b.GetFootprints():
    ref = f.GetReference()
    silk = pcbnew.B_SilkS if f.IsFlipped() else pcbnew.F_SilkS
    cu, crt, fab = SIDES[silk]
    c = f.GetCourtyard(crt)
    if c.OutlineCount():
        hard[silk].append((box(c.BBox()), ref, 'body'))
    for p in f.Pads():
        for s in SIDES:
            if p.IsOnLayer(SIDES[s][0]):
                hard[s].append((box(p.GetBoundingBox(), 0.1), ref, 'pad'))
    r = f.Reference()
    if r.IsVisible() and r.GetLayer() in SIDES:
        texts[uid(r)] = (r, r.GetLayer(), ref)
labels = []
for g in b.GetDrawings():
    if g.GetClass() == 'PCB_TEXT' and g.GetLayer() in SIDES:
        texts[uid(g)] = (g, g.GetLayer(), None)
        labels.append(g)


def clashes(t, silk, own, me):
    bb = box(t.GetBoundingBox(), 0.1)
    if bb[0] < edge.GetLeft() + 0.4 * MM or bb[2] > edge.GetRight() - 0.4 * MM or bb[1] < edge.GetTop() + 0.4 * MM or bb[3] > edge.GetBottom() - 0.4 * MM:
        return 99, 0
    n = 0
    for o, ref, kind in hard[silk]:
        if hit(bb, o) and not (ref == own and kind == 'body' and me == 'label'):
            n += 1
    for k, (o, ly, ref) in texts.items():
        if ly == silk and k != uid(t) and hit(bb, box(o.GetBoundingBox())):
            n += 1
    return n, sum(1 for v in vias if hit(bb, v))


def place(t, silk, f, me):
    own = f.GetReference()
    pb = None
    for p in f.Pads():
        q = box(p.GetBoundingBox())
        pb = q if pb is None else (min(pb[0], q[0]), min(pb[1], q[1]), max(pb[2], q[2]), max(pb[3], q[3]))
    cx, cy = (pb[0] + pb[2]) // 2, (pb[1] + pb[3]) // 2
    old = (t.GetPosition(), t.GetTextAngleDegrees())
    best = None
    for ang in (0, 90):
        t.SetTextAngleDegrees(ang)
        t.SetPosition(pcbnew.VECTOR2I(cx, cy))
        tb = t.GetBoundingBox()
        hw, hh = tb.GetWidth() // 2, tb.GetHeight() // 2
        for k, gap in enumerate((0.25, 0.6, 1.0, 1.6)):
            g = int(gap * MM)
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                x = cx + dx * ((pb[2] - pb[0]) // 2 + hw + g)
                y = cy + dy * ((pb[3] - pb[1]) // 2 + hh + g)
                t.SetPosition(pcbnew.VECTOR2I(x, y))
                h, v = clashes(t, silk, own, me)
                score = (h, v, k, ang)
                if best is None or score < best[0]:
                    best = (score, x, y, ang)
    if best[0][0] == 0:
        t.SetTextAngleDegrees(best[3])
        t.SetPosition(pcbnew.VECTOR2I(best[1], best[2]))
        return best[0]
    t.SetTextAngleDegrees(old[1])
    t.SetPosition(old[0])
    return None


stat = collections.Counter()
# test points: reference to fab, label beside the pad
tps = {f.GetReference(): f for f in b.GetFootprints() if f.GetReference().startswith('TP')}
byname = collections.defaultdict(list)
for r, f in tps.items():
    byname[f.GetValue().replace('TP ', '').strip()].append(f)
pairs = []
for g in labels:
    cands = [f for f in byname.get(g.GetText(), []) if (pcbnew.B_SilkS if f.IsFlipped() else pcbnew.F_SilkS) == g.GetLayer()]
    if not cands:
        continue
    p = g.GetPosition()
    f = min(cands, key=lambda f: (f.GetPosition().x - p.x) ** 2 + (f.GetPosition().y - p.y) ** 2)
    if (f.GetPosition().x - p.x) ** 2 + (f.GetPosition().y - p.y) ** 2 <= (6 * MM) ** 2:
        pairs.append((g, f))
for g, f in pairs:
    ref = f.Reference()
    if uid(ref) in texts:
        silk = texts.pop(uid(ref))[1]
        ref.SetLayer(SIDES[silk][2])
        stat['tp ref to fab'] += 1
for g, f in pairs:
    g.SetTextSize(pcbnew.VECTOR2I(int(0.8 * MM), int(0.8 * MM)))
    g.SetTextThickness(int(0.15 * MM))
    r = place(g, g.GetLayer(), f, 'label')
    stat['tp label placed' if r else 'tp label left'] += 1
    if not r:
        print('no clean spot for label', g.GetText())
# references that collide
for f in b.GetFootprints():
    ref = f.Reference()
    if uid(ref) not in texts:
        continue
    silk = texts[uid(ref)][1]
    h, v = clashes(ref, silk, f.GetReference(), 'ref')
    if h == 0 and v == 0:
        continue
    r = place(ref, silk, f, 'ref')
    if r:
        stat['ref moved'] += 1
    elif h and PASSIVE.match(f.GetReference()):
        del texts[uid(ref)]
        ref.SetLayer(SIDES[silk][2])
        stat['ref to fab'] += 1
    else:
        stat['ref left'] += 1
b.Save(PCB)
print(dict(stat))
