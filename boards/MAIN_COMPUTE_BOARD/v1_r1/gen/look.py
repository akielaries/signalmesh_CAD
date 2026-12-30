import json, sys
import pcbnew, snet
from snet import Win, LAYERS
from rt import RT
# print the router's view around a point on chosen layers, plus the nets of nearby copper
mm = pcbnew.ToMM
r = RT(sys.argv[1]); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
nc = {k.split('/')[-1]: v for k, v in json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/nc.json')).items()}
net, x, y = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]); ls = [int(c) for c in sys.argv[5]]; n = int(sys.argv[6]) if len(sys.argv) > 6 else 10
w = Win(r, (x - 5, y - 5, x + 5, y + 5), {net}, nc, nc.get(net, 0.127), [])
i, j = w.cell(x, y)
for l in ls:
    print(net, LAYERS[l], 'centre (%.1f, %.1f), 0.1 mm per char' % (x, y))
    for b in range(j - n, j + n + 1):
        print('   ' + ''.join(('S' if (a == i and b == j) else ('#' if w.tm[l][b, a] else ('v' if not w.vm[b, a] else '.'))) for a in range(i - 2 * n, i + 2 * n + 1)))
    near = {}
    for t in r.tr:
        if t[0] == LAYERS[l] and t[6] != net:
            d = r.pseg(x, y, *t[1:5])
            if d < n * 0.1 + 0.3: near[t[6]] = min(near.get(t[6], 9), round(d, 2))
    print('   tracks within reach:', sorted(near.items(), key=lambda kv: kv[1])[:14])
print('vias:', sorted((round(((v[0] - x) ** 2 + (v[1] - y) ** 2) ** 0.5, 2), v[3], round(v[0], 2), round(v[1], 2)) for v in r.vi if abs(v[0] - x) < n * 0.1 + 0.3 and abs(v[1] - y) < n * 0.1 + 0.3)[:14])
