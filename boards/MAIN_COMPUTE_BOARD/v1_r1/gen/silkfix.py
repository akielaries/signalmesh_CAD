import math
import sys

import pcbnew

# targeted silkscreen fix: only the references named in a drc report (silk overlapping pads or other silk) are
# moved, to the nearest spot just outside their part that is clear; every other reference stays put and counts
# as an obstacle. a reference with no clear spot is left where it was. usage: silkfix.py <board> <drc.json>
import json
import re
PCB = sys.argv[1]
MOVE = set()
for x in json.load(open(sys.argv[2]))['violations']:
    if x['type'] in ('silk_overlap', 'silk_over_copper'):
        for i in x['items']:
            m = re.match(r"Reference field of (\S+)", i['description'])
            if m:
                MOVE.add(m.group(1))
MM = 1e6
SIZES = None
GAP = 0.15
b = pcbnew.LoadBoard(PCB)
edge = b.GetBoardEdgesBoundingBox()
EX0, EY0, EX1, EY1 = edge.GetLeft() / MM + 0.3, edge.GetTop() / MM + 0.3, edge.GetRight() / MM - 0.3, edge.GetBottom() / MM - 0.3
rects = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
segs = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
CELL = 3.0
grid = {pcbnew.F_SilkS: {}, pcbnew.B_SilkS: {}}


def add_rect(ly, r):
    rects[ly].append(r)
    for cx in range(int(r[0] // CELL), int(r[2] // CELL) + 1):
        for cy in range(int(r[1] // CELL), int(r[3] // CELL) + 1):
            grid[ly].setdefault((cx, cy), []).append(('r', r))


def add_seg(ly, s):
    x0, y0, x1, y1, w = s
    for cx in range(int((min(x0, x1) - w) // CELL), int((max(x0, x1) + w) // CELL) + 1):
        for cy in range(int((min(y0, y1) - w) // CELL), int((max(y0, y1) + w) // CELL) + 1):
            grid[ly].setdefault((cx, cy), []).append(('s', s))


def bbox(it, pad=0.0):
    r = it.GetBoundingBox()
    return (r.GetLeft() / MM - pad, r.GetTop() / MM - pad, r.GetRight() / MM + pad, r.GetBottom() / MM + pad)


side = lambda f: pcbnew.B_SilkS if f.IsFlipped() else pcbnew.F_SilkS
# obstacles: exposed pads (both sides for through-hole), silkscreen lines of every footprint, board silkscreen
for f in b.GetFootprints():
    for p in f.Pads():
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        for ly in ((pcbnew.F_SilkS, pcbnew.B_SilkS) if tht else (side(f),)):
            add_rect(ly, bbox(p, GAP))
    for g in f.GraphicalItems():
        ly = g.GetLayer()
        if ly not in rects or g.GetClass() != 'PCB_SHAPE':
            continue
        w = g.GetWidth() / MM / 2 + GAP
        if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            s, e = g.GetStart(), g.GetEnd()
            add_seg(ly, (s.x / MM, s.y / MM, e.x / MM, e.y / MM, w))
        elif g.GetShape() == pcbnew.SHAPE_T_RECT:
            s, e = g.GetStart(), g.GetEnd()
            x0, y0, x1, y1 = s.x / MM, s.y / MM, e.x / MM, e.y / MM
            for q in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
                add_seg(ly, q + (w,))
        else:
            add_rect(ly, bbox(g, GAP))
for d in b.GetDrawings():
    if d.GetLayer() in rects:
        add_rect(d.GetLayer(), bbox(d, GAP))
for f in b.GetFootprints():
    r = f.Reference()
    if f.GetReference() not in MOVE and r.IsVisible() and r.GetLayer() in rects:
        add_rect(r.GetLayer(), bbox(r, GAP))
    v = f.Value()
    if v.IsVisible() and v.GetLayer() in rects:
        add_rect(v.GetLayer(), bbox(v, GAP))


def sd(px, py, s):
    x0, y0, x1, y1 = s[:4]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - x0 - t * dx, py - y0 - t * dy)


def free(ly, r):
    if r[0] < EX0 or r[1] < EY0 or r[2] > EX1 or r[3] > EY1:
        return False
    seen = set()
    for cx in range(int(r[0] // CELL), int(r[2] // CELL) + 1):
        for cy in range(int(r[1] // CELL), int(r[3] // CELL) + 1):
            for kind, o in grid[ly].get((cx, cy), ()):
                if id(o) in seen:
                    continue
                seen.add(id(o))
                if kind == 'r':
                    if not (r[2] <= o[0] or o[2] <= r[0] or r[3] <= o[1] or o[3] <= r[1]):
                        return False
                else:
                    # segment against rectangle: sample the segment
                    n = max(2, int(math.hypot(o[2] - o[0], o[3] - o[1]) / 0.1))
                    for k in range(n + 1):
                        px, py = o[0] + (o[2] - o[0]) * k / n, o[1] + (o[3] - o[1]) * k / n
                        if r[0] - o[4] < px < r[2] + o[4] and r[1] - o[4] < py < r[3] + o[4]:
                            return False
    return True


placed = fallback = hidden = 0
fps = sorted(b.GetFootprints(), key=lambda f: -f.GetBoundingBox(False).GetArea())
for f in fps:
    ref = f.Reference()
    if f.GetReference() not in MOVE:
        continue
    keep = (ref.GetPosition(), ref.GetTextAngleDegrees(), ref.GetLayer(), ref.GetTextSize(), ref.GetTextThickness(), ref.IsMirrored())
    SZ = ((ref.GetTextSize().y / MM, ref.GetTextThickness() / MM),)
    ly = side(f)
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    cb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    x0, y0, x1, y1 = cb.GetLeft() / MM, cb.GetTop() / MM, cb.GetRight() / MM, cb.GetBottom() / MM
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ok = False
    for si, (size, th) in enumerate(SZ):
        ref.SetLayer(ly)
        ref.SetMirrored(ly == pcbnew.B_SilkS)
        ref.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
        ref.SetTextThickness(int(th * MM))
        ref.SetVisible(True)
        ref.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        ref.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        h = size / 2 + 0.25
        cands = [(cx, y0 - h, 0), (cx, y1 + h, 0), (x0 - h, cy, 90), (x1 + h, cy, 90),
                 (x0 + (x1 - x0) * 0.25, y0 - h, 0), (x0 + (x1 - x0) * 0.75, y0 - h, 0),
                 (x0 + (x1 - x0) * 0.25, y1 + h, 0), (x0 + (x1 - x0) * 0.75, y1 + h, 0)]
        for px, py, rot in cands:
            ref.SetTextAngleDegrees(rot)
            ref.SetPosition(pcbnew.VECTOR2I(int(round(px * MM)), int(round(py * MM))))
            r = bbox(ref)
            if free(ly, r):
                add_rect(ly, (r[0] - GAP, r[1] - GAP, r[2] + GAP, r[3] + GAP))
                ok = True
                break
        if ok:
            placed += si == 0
            fallback += si == 1
            break
    if not ok:
        # no clear spot: leave it exactly as it was
        ref.SetPosition(keep[0]); ref.SetTextAngleDegrees(keep[1]); ref.SetLayer(keep[2])
        ref.SetTextSize(keep[3]); ref.SetTextThickness(keep[4]); ref.SetMirrored(keep[5])
        hidden += 1
b.Save(PCB)
print('moved %d of %d colliding references; %d had no clear spot and stay' % (placed, len(MOVE), hidden))
