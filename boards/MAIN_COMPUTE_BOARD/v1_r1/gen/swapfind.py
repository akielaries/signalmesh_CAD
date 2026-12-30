import collections, json, math, re, sys, time
import pcbnew
import snet
from snet import Win, LAYERS, emit, layers_of
from rt import RT
# fpga pin reassignment for stuck general-purpose io: for every open line that ends on a bare fpga ball, try the
# free balls of the 3v3 banks and keep the one with the shortest real route. writes the moves and the new copper
board, drcj, out = sys.argv[1:4]
PINS = json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/fpga_pins.json'))
FIXED = re.compile(r'(CCLK|FPGA_M\d|INIT_B|DONE|PROGRAM|FFC_D|DDR_|GTP|FMC_|SYSCLK|BP_SYNC_CLK)')
import os
MAXPOP = int(os.environ.get('SW_POP', '250000')); HW = float(os.environ.get('SW_HW', '1.4')); ONLY = re.compile(os.environ.get('SW_ONLY', '.'))
NCAND = int(os.environ.get('SW_CAND', '28'))
mm = pcbnew.ToMM
r = RT(board); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
nc = {k.split('/')[-1]: v for k, v in json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/nc.json')).items()}
nc['AUD_DAC_LRCK'] = 0.31; nc['STM32_DAC1_OUT1'] = 0.31
lid = {ly: r.b.GetLayerID(ly) for ly in LAYERS}
e = r.b.GetBoardEdgesBoundingBox(); ex0, ey0, ex1, ey1 = mm(e.GetX()), mm(e.GetY()), mm(e.GetRight()), mm(e.GetBottom())
keep = [(ex0 - 5, ey0 - 5, ex0 + 0.3, ey1 + 5), (ex1 - 0.3, ey0 - 5, ex1 + 5, ey1 + 5), (ex0 - 5, ey0 - 5, ex1 + 5, ey0 + 0.3), (ex0 - 5, ey1 - 0.3, ex1 + 5, ey1 + 5)]
for z in r.b.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
        bb = z.GetBoundingBox(); keep.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
u = r.b.FindFootprintByReference('U100'); pad = {p.GetNumber(): p for p in u.Pads()}
free = {}
for n_, p in pad.items():
    fn = PINS.get(n_, '')
    if p.GetNetname().startswith('unconnected') and fn.startswith('IO_') and not fn.endswith('_34') and 'VREF' not in fn:
        x, y = mm(p.GetPosition().x), mm(p.GetPosition().y)
        free[n_] = (x, y, p.GetNetname().split('/')[-1], min(x - 111.5, 132.5 - x, y - 81.5, 102.5 - y))
if os.environ.get('SW_BALLS'):
    free = {k: v for k, v in free.items() if k in set(os.environ['SW_BALLS'].split(','))}
jobs = []
for u_ in json.load(open(drcj))['unconnected_items']:
    a, b = u_['items']
    for me, ot in ((a, b), (b, a)):
        m = re.match(r'Pad (\w+) \[([^\]]+)\] of U100', me['description'])
        if m and not FIXED.search(m.group(2)) and ONLY.search(m.group(2)):
            lo = layers_of(ot['description'])
            if lo: jobs.append((m.group(2).split('/')[-1], m.group(2), m.group(1), (ot['pos']['x'], ot['pos']['y']), lo))
print('stuck general io lines:', [(j[0], j[2]) for j in jobs], '| free balls', len(free), flush=True)
res = {}; moves = []
def attempt(short, ball, tgt, tl):
    x, y, padnet, depth = free[ball]
    mg = 8.0
    box = (max(min(x, tgt[0]) - mg, ex0), max(min(y, tgt[1]) - mg, ey0), min(max(x, tgt[0]) + mg, ex1), min(max(y, tgt[1]) + mg, ey1))
    w = Win(r, box, {short, padnet}, nc, nc.get(short, 0.127), keep)
    ca, cb = w.cell(x, y), w.cell(*tgt)
    path = w.astar((ca[0], ca[1], [0]), (cb[0], cb[1], tl), maxpop=MAXPOP, hw_=HW)
    if not path and not w.why.startswith('exhausted'):
        path = w.astar((cb[0], cb[1], tl), (ca[0], ca[1], [0]), maxpop=MAXPOP, hw_=HW)
        if path: path = path[::-1]
    if not path: return None
    L = sum(math.hypot(path[k + 1][1] - path[k][1], path[k + 1][2] - path[k][2]) for k in range(len(path) - 1)) * 0.1 + 3.0 * sum(1 for k in range(len(path) - 1) if path[k + 1][0] != path[k][0])
    return L, w, path
t0 = time.time()
for short, full, old, tgt, tl in sorted(jobs, key=lambda j: j[0]):
    cands = sorted(free, key=lambda b_: math.hypot(free[b_][0] - tgt[0], free[b_][1] - tgt[1]) + 2.0 * free[b_][3])
    best = None; tried = 0
    for ball in cands[:NCAND]:
        g = attempt(short, ball, tgt, tl); tried += 1
        if g and (best is None or g[0] < best[0]): best = (g[0], ball, g[1], g[2])
        if best and tried >= int(os.environ.get('SW_MIN', '10')): break
    if not best:
        print('%-14s %-5s no free ball works (%d tried)' % (short, old, tried), flush=True); continue
    L, ball, w, path = best
    items = []; tr, vi = emit(w, path, (free[ball][0], free[ball][1]), tgt, (short, full), lid, items)
    r.tr += tr; r.vi += vi; res[short] = items; moves.append([short, old, ball])
    # the chosen pad now carries the net for later searches
    for k, p in enumerate(r.pd):
        if p[6] == 'U100.' + ball: r.pd[k] = p[:4] + (short,) + p[5:]
    del free[ball]
    print('%-14s %-5s -> %-5s (%s)  route %.1f mm, %d vias' % (short, old, ball, PINS[ball], L, len(vi)), flush=True)
json.dump({'moves': moves, 'items': res}, open(out, 'w'))
print('moved %d of %d, %.0f s' % (len(moves), len(jobs), time.time() - t0))
