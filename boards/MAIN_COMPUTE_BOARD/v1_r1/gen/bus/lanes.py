import sys, json, collections
sys.path.insert(0, '/tmp/claude-1000/s/808217834692/scratchpad')
from geo import Geo, items
# corridor lanes: every ordered net with a west exit at the stm32 runs on its one layer from the fpga edge to the
# stm32 edge as flat, one 45 degree jog, flat. jogs are staggered so the bundle nests
PCB, REP, WEST, FB, OUT = sys.argv[1:6]
g = Geo(PCB)
rep = json.load(open(REP))['U11']['escapes']; west = json.load(open(WEST))['plan']; fb = json.load(open(FB))
short = lambda n: n.split('/')[-1]
out = []; done = collections.defaultdict(list); fail = []
for ly in ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu', 'In4.Cu']:
    nets = []
    for n in fb['inorder']:
        e = fb['placed'][n]
        if e['layer'] != ly: continue
        if n in west: se = west[n]['pts'][-1]
        elif n in rep and rep[n]['side'] == 'W' and rep[n]['layer'] == ly: se = rep[n]['end']
        else: continue
        nets.append((n, e['pts'][-1], se))
    nets.sort(key=lambda t: t[2][1])
    down = [t for t in nets if t[2][1] >= t[1][1]]; up = [t for t in nets if t[2][1] < t[1][1]]
    for n, fe, se in sorted(down, key=lambda t: -t[2][1]) + sorted(up, key=lambda t: t[2][1]):
        d = se[1] - fe[1]; ok = None; why = collections.Counter()
        a = fe[0] + 0.3
        while a + abs(d) <= se[0] - 0.3:
            pts = [tuple(fe), (a, fe[1]), (a + abs(d), se[1]), tuple(se)] if abs(d) > 1e-6 else [tuple(fe), tuple(se)]
            r = g.path_clear(ly, pts, 0.12, n, 0.128)
            if not r:
                ok = pts; break
            why[r] += 1
            a += 0.1
        if ok:
            for p, q in zip(ok, ok[1:]): g.add(ly, p[0], p[1], q[0], q[1], 0.12, n)
            out += items(n, ly, ok, 0.12)
            done[ly].append(short(n))
        else: fail.append('%s(%s: %s)' % (short(n), ly[:3], ', '.join(k[4:] for k, _ in why.most_common(2))))
json.dump(out, open(OUT, 'w'))
print('lanes laid:', {k: len(v) for k, v in done.items()}, 'total', sum(len(v) for v in done.values()))
print('no single-jog lane:', ' '.join(fail))
