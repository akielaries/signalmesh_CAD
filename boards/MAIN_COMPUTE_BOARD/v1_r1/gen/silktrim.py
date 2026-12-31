import sys, json, re, pcbnew
# silktrim.py board drc.json: a footprint silkscreen line that drc reports over another part's pad is cut back
# so it stops 0.15 mm short of that pad (the outline keeps its shape elsewhere)
b = pcbnew.LoadBoard(sys.argv[1]); d = json.load(open(sys.argv[2])); FM = pcbnew.FromMM; n = 0
segs = {}
for f in b.GetFootprints():
    for g in f.GraphicalItems():
        if g.GetClass() == 'PCB_SHAPE' and g.GetShape() == pcbnew.SHAPE_T_SEGMENT: segs[g.m_Uuid.AsString()] = g
pads = {p.m_Uuid.AsString(): p for f in b.GetFootprints() for p in f.Pads()}
for v in d['violations']:
    if v['type'] != 'silk_over_copper': continue
    us = [i['uuid'] for i in v['items']]; g = next((segs[u] for u in us if u in segs), None); p = next((pads[u] for u in us if u in pads), None)
    if g is None or p is None: continue
    bb = p.GetBoundingBox(); bb.Inflate(FM(0.15) + g.GetWidth() // 2)
    s, e = g.GetStart(), g.GetEnd()
    # walk in from each end; keep the longer clear part
    N = 400; inside = [bb.Contains(pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * k / N), int(s.y + (e.y - s.y) * k / N))) for k in range(N + 1)]
    if not any(inside): continue
    first, last = inside.index(True), N - inside[::-1].index(True)
    P = lambda k: pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * k / N), int(s.y + (e.y - s.y) * k / N))
    if first >= N - last: g.SetEnd(P(max(first - 1, 0)))
    else: g.SetStart(P(min(last + 1, N)))
    n += 1
pcbnew.SaveBoard(sys.argv[1], b); print('trimmed', n, 'silk lines')
