import sys, json, collections
sys.path.insert(0, '/tmp/claude-1000/s/808217834692/scratchpad')
from geo import Geo, items
# stm32 side: fpga-bound nets that leave north, south or east get a via beside the ball and a ball-line
# channel under the package to the west edge instead, where one is free
PCB, REP, OUT = sys.argv[1:4]
g = Geo(PCB); b = g.b
rep = json.load(open(REP))['U11']['escapes']
u = b.FindFootprintByReference('U100'); s = b.FindFootprintByReference('U11')
fn = {p.GetNetname() for p in u.Pads()}
XW = 150.4; P = 0.8; H = 0.4
PREF = ['In5.Cu', 'B.Cu', 'In2.Cu', 'In4.Cu']
todo = []
for p in s.Pads():
    n = p.GetNetname()
    if n in fn and n and n != 'GND' and not n.startswith('+') and (n not in rep or rep[n]['side'] != 'W'):
        todo.append((n, p.GetPosition().x / 1e6, p.GetPosition().y / 1e6))
def options(n, bx, by):
    o = []
    for sx in (-H, H):
        for sy in (-H, H):
            vx, vy = bx + sx, by + sy
            if g.via_clear(vx, vy, 0.4, n, 0.09) or g.clear('F.Cu', bx, by, vx, vy, 0.1, n, 0.09):
                continue
            for row in (vy - H, vy + H):
                for k, ly in enumerate(PREF):
                    pts = [(vx, vy), (vx - H, row), (XW, row)]
                    if not g.path_clear(ly, pts, 0.1, n, 0.09):
                        o.append((k, vx - XW, ly, (vx, vy), pts))
    return sorted(o)
plan = {}; left = list(todo)
while left:
    opt = {t[0]: options(*t) for t in left}
    left.sort(key=lambda t: (len({(o[2], o[4][1][1]) for o in opt[t[0]]}), -t[1]))
    n, bx, by = left.pop(0)
    if not opt[n]:
        continue
    k, _, ly, via, pts = opt[n][0]
    plan[n] = dict(layer=ly, via=via, pts=pts, ball=(bx, by))
    g.addvia(via[0], via[1], 0.4, n); g.add('F.Cu', bx, by, via[0], via[1], 0.1, n)
    for a, c in zip(pts, pts[1:]): g.add(ly, a[0], a[1], c[0], c[1], 0.1, n)
out = []
for n, e in plan.items():
    v = e['via']
    out.append(['PCB_VIA', n, 0, int(round(v[0] * 1e6)), int(round(v[1] * 1e6)), int(round(v[0] * 1e6)), int(round(v[1] * 1e6)), 400000, 200000])
    out += items(n, 'F.Cu', [e['ball'], v], 0.1) + items(n, e['layer'], e['pts'], 0.1)
json.dump(dict(plan=plan, items=out), open(OUT, 'w'))
print('non-west fpga nets %d, moved to a west channel %d' % (len(todo), len(plan)), dict(collections.Counter(e['layer'] for e in plan.values())))
print('still not west:', ' '.join('%s(%s)' % (n.split('/')[-1], rep[n]['side'] + ' ' + rep[n]['layer'][:3] if n in rep else 'none') for n, _, _ in todo if n not in plan))
