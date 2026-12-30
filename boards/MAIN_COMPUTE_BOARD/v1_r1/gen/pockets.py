import json, re, sys, collections
import numpy as np, scipy.ndimage as ndi
import pcbnew
from snet import Win, LAYERS, layers_of
from rt import RT
# for every open line: flood from each end through all layers; if an end is boxed in, name the nets whose
# copper forms the walls of its pocket (per layer) so the blocker can be moved by hand
mm = pcbnew.ToMM
r = RT(sys.argv[1]); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
nc = {k.split('/')[-1]: v for k, v in json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/nc.json')).items()}
nc['AUD_DAC_LRCK'] = 0.31; nc['STM32_DAC1_OUT1'] = 0.31
st = ndi.generate_binary_structure(2, 2)
skip = re.compile(r'^(DDR_|FFC_D1_)')
for u in json.load(open(sys.argv[2]))['unconnected_items']:
    a, b = u['items']; net = re.search(r'\[([^\]]+)\]', a['description']).group(1).split('/')[-1]
    if skip.match(net): continue
    for it in (a, b):
        ls = layers_of(it['description'])
        if not ls: continue
        x, y = it['pos']['x'], it['pos']['y']
        w = Win(r, (x - 6, y - 6, x + 6, y + 6), {net}, nc, nc.get(net, 0.127), [(50, 147.0, 190.8, 150.0), (50, 50.0, 190.8, 53.0)])
        i, j = w.cell(x, y); free = [~t for t in w.tm]; reach = [np.zeros_like(w.tm[0]) for _ in range(4)]
        for l in ls: reach[l][j, i] = True; free[l][j, i] = True
        while True:
            n0 = sum(int(q.sum()) for q in reach)
            for l in range(4): reach[l] = ndi.binary_propagation(reach[l], structure=st, mask=free[l])
            vok = (reach[0] | reach[1] | reach[2] | reach[3]) & ~w.vm
            for l in range(4): reach[l] |= vok & free[l]
            if sum(int(q.sum()) for q in reach) == n0: break
        cells = sum(int(q.sum()) for q in reach)
        edge = any(q[0, :].any() or q[-1, :].any() or q[:, 0].any() or q[:, -1].any() for q in reach)
        desc = re.sub(r' \[[^\]]+\]', '', it['description']).split(', length')[0][:26]
        if edge:
            continue
        walls = collections.Counter()
        for l in range(4):
            if not reach[l].any(): continue
            ring = ndi.binary_dilation(reach[l], structure=st, iterations=4) & ~reach[l]
            jj, ii = np.nonzero(ring)
            if not len(ii): continue
            x0, x1, y0, y1 = w.x0 + ii.min() * 0.1, w.x0 + ii.max() * 0.1, w.y0 + jj.min() * 0.1, w.y0 + jj.max() * 0.1
            for t in r.tr:
                if t[0] == LAYERS[l] and t[6] != net and max(t[1], t[3]) > x0 - 0.2 and min(t[1], t[3]) < x1 + 0.2 and max(t[2], t[4]) > y0 - 0.2 and min(t[2], t[4]) < y1 + 0.2: walls[(t[6], LAYERS[l][:3])] += 1
            for v in r.vi:
                if v[3] != net and x0 - 0.3 < v[0] < x1 + 0.3 and y0 - 0.3 < v[1] < y1 + 0.3: walls[(v[3], 'via')] += 1
            for p in r.pd:
                if p[4] != net and LAYERS[l] in p[5] and p[2] > x0 - 0.1 and p[0] < x1 + 0.1 and p[3] > y0 - 0.1 and p[1] < y1 + 0.1: walls[(p[4] or p[6], 'pad')] += 1
        vfree = int(((reach[0] | reach[1] | reach[2] | reach[3]) & ~w.vm).sum())
        print('%-15s %-26s (%.1f,%.1f) pocket %5d cells on %s, via spots %d; walls: %s' % (net, desc, x, y, cells, '/'.join(LAYERS[l][:3] for l in range(4) if reach[l].any()), vfree, ' '.join('%s[%s]' % k for k, _ in walls.most_common(9))), flush=True)
