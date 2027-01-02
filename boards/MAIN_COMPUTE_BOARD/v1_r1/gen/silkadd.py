import math
import os
import sys

import pcbnew

# silkadd.py <in> <out> <log.json>: add-only silkscreen reference pass. references already visible on silkscreen stay
# where they are and count as obstacles; a reference that is on the fab layer or hidden is put on its side's
# silkscreen beside its part where it covers no pad, via hole, other part or other silkscreen. one that fits
# nowhere stays as it was. test points, fiducials, holes and graphics are skipped
import json
import os
# env SILK_SIZES='0.6/0.1,0.5/0.09': text sizes to try; env SILK_FARS='0,0.5,1': distances to try
# env SILK_NOCRT=1: other parts' courtyards are no obstacle (their pads and outlines still are)
# env SILK_VIAOK=1: text may cross (tented) via holes; env SILK_FAR=1: also try spots up to 1.5 mm from the part
PCB = sys.argv[1]
MM = 1e6
SIZES = ((0.8, 0.15), (0.7, 0.12))   # the board rules ask for 0.7 mm minimum text height
if os.environ.get('SILK_SIZES'):
    SIZES = tuple(tuple(float(v) for v in p.split('/')) for p in os.environ['SILK_SIZES'].split(','))
FARS = tuple(float(v) for v in os.environ['SILK_FARS'].split(',')) if os.environ.get('SILK_FARS') else None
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



# extra obstacles: every part's courtyard, via holes, references already on silkscreen
court = {}
for f in b.GetFootprints():
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    cb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    court[f.GetReference()] = (cb.GetLeft() / MM, cb.GetTop() / MM, cb.GetRight() / MM, cb.GetBottom() / MM)
    if not os.environ.get('SILK_NOCRT'):
        add_rect(side(f), court[f.GetReference()])
    ref = f.Reference()
    if ref.IsVisible() and ref.GetLayer() in rects:
        add_rect(ref.GetLayer(), bbox(ref, GAP))
    for fld in f.GetFields():
        if fld.IsVisible() and fld.GetLayer() in rects and not fld.IsReference():
            add_rect(fld.GetLayer(), bbox(fld, GAP))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T and not os.environ.get('SILK_VIAOK'):
        p, r = t.GetPosition(), t.GetDrill() / MM / 2 + 0.1
        for ly in rects:
            add_rect(ly, (p.x / MM - r, p.y / MM - r, p.x / MM + r, p.y / MM + r))

log, nofit = [], []
fps = sorted(b.GetFootprints(), key=lambda f: -f.GetBoundingBox(False).GetArea())
for f in fps:
    ref = f.Reference()
    name = f.GetReference()
    if not name or name.startswith(('H', 'G', 'REF', 'TP', 'FID')):
        continue
    if ref.IsVisible() and ref.GetLayer() in rects:
        continue
    ly = side(f)
    x0, y0, x1, y1 = court[name]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    old = (ref.GetLayer(), ref.IsMirrored(), ref.GetTextSize().x, ref.GetTextThickness(), ref.IsVisible(), ref.GetHorizJustify(),
           ref.GetVertJustify(), ref.GetTextAngleDegrees(), ref.GetPosition().x, ref.GetPosition().y)
    ok = False
    for size, th in SIZES:
        ref.SetLayer(ly)
        ref.SetMirrored(ly == pcbnew.B_SilkS)
        ref.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
        ref.SetTextThickness(int(th * MM))
        ref.SetVisible(True)
        ref.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        ref.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        cands = []
        for extra in (FARS or ((0.0, 0.35, 0.7, 1.05, 1.4) if os.environ.get('SILK_FAR') else (0.0, 0.35, 0.7))):
            h = size / 2 + 0.1 + extra
            for fr in (0.5, 0.25, 0.75, 0.0, 1.0):
                cands += [(x0 + (x1 - x0) * fr, y0 - h, 0), (x0 + (x1 - x0) * fr, y1 + h, 0),
                          (x0 - h, y0 + (y1 - y0) * fr, 90), (x1 + h, y0 + (y1 - y0) * fr, 90)]
            # beside the part, reading horizontally
            ref.SetTextAngleDegrees(0)
            ref.SetPosition(pcbnew.VECTOR2I(0, 0))
            wtxt = (bbox(ref)[2] - bbox(ref)[0]) / 2 + 0.1 + extra
            cands += [(x0 - wtxt, cy, 0), (x1 + wtxt, cy, 0)]
        if os.environ.get('SILK_BODY') and name.startswith(('U', 'Q')):
            cands = [(cx, cy, 0), (cx, cy, 90)] + cands
        for px, py, rot in cands:
            ref.SetTextAngleDegrees(rot)
            ref.SetPosition(pcbnew.VECTOR2I(int(round(px * MM)), int(round(py * MM))))
            r = bbox(ref)
            if free(ly, r):
                add_rect(ly, (r[0] - GAP, r[1] - GAP, r[2] + GAP, r[3] + GAP))
                ok = True
                break
        if ok:
            log.append([name, 'F' if ly == pcbnew.F_SilkS else 'B', px, py, rot, size])
            break
    if not ok:
        ref.SetLayer(old[0])
        ref.SetMirrored(old[1])
        ref.SetTextSize(pcbnew.VECTOR2I(old[2], old[2]))
        ref.SetTextThickness(old[3])
        ref.SetVisible(old[4])
        ref.SetHorizJustify(old[5])
        ref.SetVertJustify(old[6])
        ref.SetTextAngleDegrees(old[7])
        ref.SetPosition(pcbnew.VECTOR2I(old[8], old[9]))
        nofit.append(name)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump({'placed': log, 'nofit': nofit}, open(sys.argv[3], 'w'))
print('SILKADD placed', len(log), 'no room', len(nofit))
