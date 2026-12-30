import json, sys, re
import pcbnew, snet
from snet import Win
from rt import RT
# which free fpga io balls can actually get out of the ball field right now
mm = pcbnew.ToMM
r = RT(sys.argv[1]); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
PINS = json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/fpga_pins.json'))
u = r.b.FindFootprintByReference('U100'); out = []
for p in u.Pads():
    fn = PINS.get(p.GetNumber(), '')
    if p.GetNetname().startswith('unconnected') and fn.startswith('IO_') and not fn.endswith('_34') and 'VREF' not in fn:
        x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
        w = Win(r, (x - 14, y - 14, x + 14, y + 14), {p.GetNetname().split('/')[-1], 'x'}, {}, 0.127, [])
        c = w.cell(x, y)
        w.astar((c[0], c[1], [0]), (0, 0, [0]), maxpop=6000)
        out.append((p.GetNumber(), fn, x, y, w.why))
ok = [o for o in out if o[4].startswith('limit')]
print('escapable free balls:', len(ok), 'of', len(out))
for o in ok: print('  ', o[0], o[1], o[2], o[3])
print('boxed in:', ' '.join(o[0] for o in out if not o[4].startswith('limit')))
