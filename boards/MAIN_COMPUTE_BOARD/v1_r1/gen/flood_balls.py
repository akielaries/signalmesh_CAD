import json, sys
import numpy as np, scipy.ndimage as ndi
import pcbnew
from snet import Win, LAYERS
from rt import RT
# free fpga balls whose copper can truly reach open board (flood through all four layers), with the layers it needs
mm = pcbnew.ToMM
r = RT(sys.argv[1]); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
PINS = json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/fpga_pins.json'))
tx, ty = float(sys.argv[2]), float(sys.argv[3])
st = ndi.generate_binary_structure(2, 2)
u = r.b.FindFootprintByReference('U100'); good = []
names = [a for a in sys.argv[4:]]
for p in u.Pads():
    fn = PINS.get(p.GetNumber(), '')
    isfree = p.GetNetname().startswith('unconnected') and fn.startswith('IO_') and not fn.endswith('_34') and 'VREF' not in fn
    if not (isfree or p.GetNumber() in names): continue
    x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
    w = Win(r, (min(x, tx) - 10, min(y, ty) - 10, max(x, tx) + 10, min(max(y, ty) + 10, 146.6)), {p.GetNetname().split('/')[-1]}, {}, 0.127, [])
    i, j = w.cell(x, y); gi, gj = w.cell(tx, ty)
    free = [~t for t in w.tm]; free[0][j, i] = True
    reach = [np.zeros_like(w.tm[0]) for _ in range(4)]; reach[0][j, i] = True
    while True:
        n0 = sum(int(a.sum()) for a in reach)
        for l in range(4): reach[l] = ndi.binary_propagation(reach[l], structure=st, mask=free[l])
        vok = (reach[0] | reach[1] | reach[2] | reach[3]) & ~w.vm
        for l in range(4): reach[l] |= vok & free[l]
        if sum(int(a.sum()) for a in reach) == n0: break
    hit = any(reach[l][max(0, gj - 12):gj + 12, max(0, gi - 12):gi + 12].any() for l in range(4))
    if hit: good.append(p.GetNumber())
    print('%-5s %-26s %s  cells %d' % (p.GetNumber(), fn, 'REACHES' if hit else 'boxed', sum(int(a.sum()) for a in reach)), flush=True)
print('reach the target:', ','.join(good))
