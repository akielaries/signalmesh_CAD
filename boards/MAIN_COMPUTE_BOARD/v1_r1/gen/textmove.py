import sys, pcbnew
# textmove.py board text...: move named board silkscreen texts to the nearest spot clear of pads, holes and other silk
b = pcbnew.LoadBoard(sys.argv[1]); names = set(sys.argv[2:]); mm = pcbnew.ToMM; FM = pcbnew.FromMM
def box(bb, m=0.0): return (mm(bb.GetX()) - m, mm(bb.GetY()) - m, mm(bb.GetRight()) + m, mm(bb.GetBottom()) + m)
def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
for d in list(b.GetDrawings()):
    if d.GetClass() != 'PCB_TEXT' or d.GetText() not in names: continue
    ly = d.GetLayer(); back = ly == pcbnew.B_SilkS; cu = pcbnew.B_Cu if back else pcbnew.F_Cu; obs = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(cu) or p.HasHole(): obs.append(box(p.GetBoundingBox(), 0.2))
        for g in f.GraphicalItems():
            if g.GetLayer() == ly: obs.append(box(g.GetBoundingBox(), 0.1))
        for fld in (f.Reference(), f.Value()):
            if fld.IsVisible() and fld.GetLayer() == ly: obs.append(box(fld.GetBoundingBox(), 0.1))
    for o in b.GetDrawings():
        if o is not d and o.GetLayer() == ly and o.m_Uuid != d.m_Uuid: obs.append(box(o.GetBoundingBox(), 0.1))
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T: obs.append(box(t.GetBoundingBox(), 0.05))
    e = box(b.GetBoardEdgesBoundingBox(), -0.8); bb = box(d.GetBoundingBox()); best = None
    for r in range(0, 61):
        for i in range(-r, r + 1):
            for j in range(-r, r + 1):
                if max(abs(i), abs(j)) != r: continue
                dx, dy = i * 0.25, j * 0.25; c = (bb[0] + dx, bb[1] + dy, bb[2] + dx, bb[3] + dy)
                if c[0] < e[0] or c[1] < e[1] or c[2] > e[2] or c[3] > e[3] or any(hit(c, o) for o in obs): continue
                if best is None or dx * dx + dy * dy < best[0]: best = (dx * dx + dy * dy, dx, dy)
        if best: break
    if best:
        d.Move(pcbnew.VECTOR2I(FM(best[1]), FM(best[2]))); print('moved', d.GetText(), 'by', best[1], best[2])
    else: print('no spot for', d.GetText())
pcbnew.SaveBoard(sys.argv[1], b)
