import json, sys, re, pcbnew
# widen the section's thin supply traces to 0.25 mm; with a drc report, put back the ones that then violate
brd = sys.argv[1]
NETS = ('ETH_AVDD', 'ETH_VDDCR', 'ETH_A1V8')
b = pcbnew.LoadBoard(brd)
if len(sys.argv) > 2:
    bad = set()
    for v in json.load(open(sys.argv[2]))['violations']:
        if v['type'] in ('clearance', 'hole_clearance', 'shorting_items', 'tracks_crossing', 'copper_edge_clearance'):
            for i in v['items']:
                if any(n in i['description'] for n in NETS) and i['description'].startswith('Track'):
                    bad.add((round(i['pos']['x'], 2), round(i['pos']['y'], 2)))
    n = 0
    for t in b.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname().split('/')[-1] in NETS and t.GetWidth() == 250000:
            if any((round(p.x / 1e6, 2), round(p.y / 1e6, 2)) in bad for p in (t.GetStart(), t.GetEnd())):
                t.SetWidth(127000); n += 1
    print('narrowed back', n, 'of', len(bad))
else:
    n = 0
    for t in b.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname().split('/')[-1] in NETS and t.GetWidth() < 200000:
            t.SetWidth(250000); n += 1
    print('widened', n)
b.Save(brd)
