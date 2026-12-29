import sys, json, collections, re
sys.path.insert(0, '/tmp/claude-1000/s/808217834692/scratchpad')
from geo import Geo, items
# fpga side: every stm32-facing net gets a ball, a via site and a straight channel to the east edge, so that on
# each layer the nets leave the fpga in the same top-to-bottom order as they arrive from the stm32
PCB, REP, WEST, OUT = sys.argv[1:5]
g = Geo(PCB); b = g.b
rep = json.load(open(REP))['U11']['escapes']; west = json.load(open(WEST))['plan']
u = b.FindFootprintByReference('U100'); s = b.FindFootprintByReference('U11')
sn = {p.GetNetname() for p in s.Pads()}
XE = 135.0
ball = {}; cur = {}
for p in u.Pads():
    n = p.GetNetname(); q = p.GetPosition()
    ball[p.GetNumber()] = (q.x / 1e6, q.y / 1e6)
    if n in sn and n and n != 'GND' and not n.startswith('+'):
        cur[n] = p.GetNumber()
free = [p.GetNumber() for p in u.Pads() if p.GetNetname().startswith('unconnected') and p.GetPosition().x / 1e6 >= 121]
EAST = max(v[0] for v in ball.values())
# retag the fpga pads so a path may start on whichever ball it is given
tag = {(round(x, 2), round(y, 2)): k for k, (x, y) in ball.items()}
o2 = []
for o in g.obs['F.Cu']:
    k = tag.get((round(o[0], 2), round(o[1], 2)))
    o2.append(o[:5] + ('BALL:' + k,) if k and o[0] == o[2] and o[1] == o[3] and o[4] < 0.3 else o)
g.obs['F.Cu'] = o2
short = lambda n: n.split('/')[-1]
FIX = re.compile(r'FMC_D(\d|1[0-5])$|FMC_CLK$|FPGA_(CCLK|DONE|INIT_B|PROGRAM_B|CSI_B|RDWR_B|PUDC_B|M\d)$')
pool = set(free) | {k for n, k in cur.items() if not FIX.search(short(n))}
INNER = ['In2.Cu', 'In5.Cu', 'B.Cu', 'In4.Cu']
want = {}
for n in cur:
    if n in west: want[n] = (west[n]['layer'], (2, west[n]['pts'][-1][1]))
    elif n in rep:
        e = rep[n]; x, y = e['end']
        key = {'W': (2, y), 'N': (1, -x), 'S': (3, x), 'E': (0, -y) if y < 99 else (4, -y)}[e['side']]
        want[n] = (e['layer'] if e['side'] == 'W' or e['layer'] != 'F.Cu' else None, key)
    else: want[n] = (None, (2, 99))
def tgt(key): return {0: 86.0, 1: 87.5, 2: key[1] - 5.0, 3: 101.5, 4: 102.5}[key[0]]
def options(ly, k):
    x, y = ball[k]; t = 'BALL:' + k; o = []
    if ly == 'F.Cu':
        col = round(EAST - x)
        cand = [[(x, y), (XE, y)]] if col == 0 else [[(x, y), (x + 0.5, y + sy), (XE, y + sy)] for sy in (-0.5, 0.5)] if col == 1 else []
        for pts in cand:
            if not g.path_clear('F.Cu', pts, 0.1, t, 0.09): o.append((pts[-1][1], k, None, pts))
        return o
    for sx in (0.5, -0.5):
        for sy in (0.5, -0.5):
            vx, vy = x + sx, y + sy
            if g.via_clear(vx, vy, 0.45, t, 0.1) or g.clear('F.Cu', x, y, vx, vy, 0.1, t, 0.09): continue
            for row in (vy - 0.5, vy + 0.5):
                for off in (-0.125, 0.125):
                    ys = row + off; dy = abs(ys - vy)
                    pts = [(vx, vy), (vx + dy, ys), (XE, ys)]
                    if not g.path_clear(ly, pts, 0.1, t, 0.09): o.append((ys, k, (vx, vy), pts))
    return o
placed = {}; used = set(); inorder = set()
def any_channel(nets):
    # no order: nearest free channel on any inner layer, fixed nets on their own ball only
    miss = []; nets = list(nets)
    def nopt(n):
        return sum(len(options(ly, cur[n])) for ly in ['F.Cu'] + INNER) if FIX.search(short(n)) else 99
    while nets:
        nets.sort(key=nopt); n = nets.pop(0)
        fx = FIX.search(short(n)); best = None
        for ly in ['In5.Cu', 'B.Cu', 'In2.Cu', 'In4.Cu', 'F.Cu']:
            for k in ([cur[n]] if fx else sorted((pool | {cur[n]}) - used)):
                if k in used: continue
                for op in options(ly, k):
                    c = abs(op[0] - tgt(want[n][1])) + (0 if k == cur[n] else 0.3) + (2 if ly == 'In4.Cu' else 0)
                    if best is None or c < best[0]: best = (c, ly, op)
        if best: commit(n, best[1], best[2])
        else: miss.append(n)
    return miss
def commit(n, ly, op):
    ys, k, via, pts = op; t = 'BALL:' + k
    if via:
        g.addvia(via[0], via[1], 0.45, t); g.add('F.Cu', ball[k][0], ball[k][1], via[0], via[1], 0.1, t)
    for a, c in zip(pts, pts[1:]): g.add(ly, a[0], a[1], c[0], c[1], 0.1, t)
    placed[n] = dict(layer=ly, ball=k, via=via, pts=pts, y=ys); used.add(k)
def run_layer(ly, nets):
    anch = {n: (e['y'], e['ball'], e['via'], e['pts']) for n, e in placed.items() if e['layer'] == ly and n in inorder}
    new = list(nets)
    nets = sorted(new + list(anch), key=lambda n: want[n][1]); ban = set()
    while True:
        allo = {k: options(ly, k) for k in (pool | {cur[n] for n in new}) - used}
        ops = sorted([op for v in allo.values() for op in v if (op[1], round(op[0], 2)) not in ban] + list(anch.values()), key=lambda a: a[0])
        INF = 1e9; f = [[0.0] * (len(ops) + 1)]; bk = []
        for i, n in enumerate(nets):
            fx = FIX.search(short(n)); row = [INF] * (len(ops) + 1); brow = [None] * (len(ops) + 1)
            # row[j]: best cost with nets 0..i handled using options below index j
            best_prev = [INF] * (len(ops) + 1)
            for j in range(len(ops) + 1):
                # skip this net
                c = f[i][j] + (5000 if n in anch else 1000)
                if c < row[j]: row[j], brow[j] = c, ('skip', j)
                if j > 0:
                    if row[j - 1] < row[j]: row[j], brow[j] = row[j - 1], ('carry', j - 1)
                    op = ops[j - 1]
                    if (op is anch[n]) if n in anch else (op[1] not in used and ((op[1] == cur[n]) if fx else (op[1] in pool))):
                        # options strictly above by 0.19
                        jj = j - 1
                        while jj > 0 and ops[jj - 1][0] > op[0] - 0.24: jj -= 1
                        c = f[i][jj] + abs(op[0] - tgt(want[n][1])) + (0.0 if op[1] == cur[n] else 0.3)
                        if c < row[j]: row[j], brow[j] = c, ('take', jj)
            f.append(row); bk.append(brow)
        j = len(ops); pick = {}
        for i in range(len(nets) - 1, -1, -1):
            while True:
                kind, pj = bk[i][j]
                if kind == 'carry': j = pj; continue
                if kind == 'take': pick[nets[i]] = ops[j - 1]
                j = pj; break
        # verify together: same ball twice, or geometry clash between picks
        seen = {}; bad = None
        for n in new:
            if n in pick:
                if pick[n][1] in seen: bad = pick[n]; break
                seen[pick[n][1]] = n
        if not bad:
            mark = {l: len(v) for l, v in g.obs.items()}; done = []
            for n in new:
                if n not in pick: continue
                ys, k, via, pts = pick[n]; t = 'BALL:' + k
                if (via and (g.via_clear(via[0], via[1], 0.45, t, 0.1) or g.clear('F.Cu', ball[k][0], ball[k][1], via[0], via[1], 0.1, t, 0.09))) or g.path_clear(ly, pts, 0.1, t, 0.09):
                    bad = pick[n]; break
                commit(n, ly, pick[n]); done.append(n); inorder.add(n)
            if bad:
                for l in list(g.obs): del g.obs[l][mark.get(l, 0):]
                for n in done: used.discard(placed[n]['ball']); del placed[n]; inorder.discard(n)
        if not bad: return [n for n in new if n not in pick]
        ban.add((bad[1], round(bad[0], 2)))
fixed = [n for n in cur if FIX.search(short(n))]
LY = ['F.Cu'] + INNER
def passes(group, name):
    left = []
    for ly in LY:
        nets = [n for n in group if want[n][0] == ly]
        miss = run_layer(ly, nets)
        print('%s %-7s nets %2d in order %2d  not placed: %s' % (name, ly, len(nets), len(nets) - len(miss), ' '.join(short(n) for n in miss)), flush=True)
        left += miss
    left += [n for n in group if want[n][0] is None]
    k = len(placed); left = any_channel(sorted(left, key=lambda n: want[n][1]))
    print('%s unordered placed %d' % (name, len(placed) - k), flush=True)
    return left
left = passes(fixed, 'fixed') + passes([n for n in cur if n not in fixed], 'free ')
print('no channel at all:', ' '.join(short(n) for n in left))
out = []; renet = {}
for n, e in placed.items():
    k = e['ball']
    if cur[n] != k: renet[k] = n
    if e['via']:
        v = e['via']; out.append(['PCB_VIA', n, 0] + [int(round(c * 1e6)) for c in (v[0], v[1], v[0], v[1])] + [450000, 200000])
        out += items(n, 'F.Cu', [ball[k], v], 0.1)
    out += items(n, e['layer'], e['pts'], 0.1)
vac = [cur[n] for n in placed if cur[n] != placed[n]['ball'] and cur[n] not in renet]
json.dump(dict(inorder=sorted(inorder), placed=placed, items=out, renet=renet, vacated=vac, left=left, want={n: [want[n][0], list(want[n][1])] for n in want}), open(OUT, 'w'))
print('placed %d of %d; balls changed %d; by layer %s' % (len(placed), len(cur), len(renet), dict(collections.Counter(e['layer'] for e in placed.values()))))
print('in ordered bundles %d; unordered (via needed): %s' % (len(inorder), ' '.join(short(n) for n in placed if n not in inorder)))
