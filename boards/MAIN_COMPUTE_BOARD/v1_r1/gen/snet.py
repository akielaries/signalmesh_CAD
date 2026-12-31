import collections, heapq, json, math, re, sys, time
import numpy as np
import pcbnew
from rt import RT
# single-net grid router that knows the board's region rules: 0.1 track / 0.09 clearance inside the two bga
# courtyards, 0.127 / class clearance outside, through vias, four signal layers, 0/45/90 only. it routes each
# open ratsnest line of the drc report and writes the new copper per net as add-only items
LAYERS = ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu']
LONG = int(__import__('os').environ.get('SNET_LONG', '5000000'))
# regions with the 0.09 mm escape rules: STM32_ESC (courtyard plus 3 mm), the fpga courtyard and the two
# FPGA_ESC strips east and south of it. VIA40: where 0.4 mm vias are used (the stm32 ball field)
BOXES = [(146.955, 87.955, 169.045, 110.045), (109.455, 79.455, 134.545, 104.545), (134.5, 79.5, 138.0, 108.0), (122.0, 104.5, 138.0, 108.0), (105.455, 115.505, 121.545, 125.595)]
VIA40 = (149.955, 90.955, 166.045, 107.045)
VIA40S = [VIA40, (105.455, 115.505, 121.545, 125.595)]      # stm32 and ddr chip ball fields
def in40(x, y): return any(b[0] < x < b[2] and b[1] < y < b[3] for b in VIA40S)
STEP = 0.1
LAYER_KEEP = [('In5.Cu', (100.0, 79.0, 109.5, 95.6)), ('In5.Cu', (98.4, 95.8, 109.8, 112.3))]   # P1V0_DECAP, P1V8_DECAP
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
S2 = math.sqrt(2)
mm = pcbnew.ToMM


class Win:
    def __init__(self, r, box, own, nc, own_clr, keep, slack=0.025, soft=False, ban=()):
        self.x0, self.y0 = math.floor(box[0]), math.floor(box[1])
        self.nx = int(round((math.ceil(box[2]) - self.x0) / STEP)) + 1
        self.ny = int(round((math.ceil(box[3]) - self.y0) / STEP)) + 1
        xs = self.x0 + np.arange(self.nx) * STEP; ys = self.y0 + np.arange(self.ny) * STEP
        X, Y = np.meshgrid(xs, ys)
        inb = np.zeros(X.shape, bool)
        for b in BOXES:
            inb |= (X > b[0] + 0.07) & (X < b[2] - 0.07) & (Y > b[1] + 0.07) & (Y < b[3] - 0.07)
        self.inb = inb
        hw = np.where(inb, 0.05, 0.0635)
        # via radius: 0.4 mm vias inside the stm32 ball field, 0.45 mm elsewhere
        v40 = np.zeros(X.shape, bool)
        for b4 in VIA40S: v40 |= (X > b4[0]) & (X < b4[2]) & (Y > b4[1]) & (Y < b4[3])
        VR = np.where(v40, 0.2, 0.225)
        tm = {ly: np.zeros(X.shape, bool) for ly in LAYERS}
        vm = np.zeros(X.shape, bool)
        x1, y1 = xs[-1], ys[-1]

        def field(ax, ay, bx, by, rad, oc):
            m = rad + max(own_clr, oc) + 0.225 + slack + 0.1
            i0 = max(0, int((min(ax, bx) - m - self.x0) / STEP)); i1 = min(self.nx, int((max(ax, bx) + m - self.x0) / STEP) + 2)
            j0 = max(0, int((min(ay, by) - m - self.y0) / STEP)); j1 = min(self.ny, int((max(ay, by) + m - self.y0) / STEP) + 2)
            if i0 >= i1 or j0 >= j1:
                return None
            xx, yy = X[j0:j1, i0:i1], Y[j0:j1, i0:i1]
            dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy
            t = np.zeros(xx.shape) if l2 < 1e-12 else np.clip(((xx - ax) * dx + (yy - ay) * dy) / l2, 0, 1)
            d = np.hypot(xx - ax - t * dx, yy - ay - t * dy) - rad
            c = np.where(inb[j0:j1, i0:i1], 0.09, max(own_clr, oc)) + slack
            return (slice(j0, j1), slice(i0, i1)), d, c

        def rfield(a, b, c_, d_, oc):
            m = max(own_clr, oc) + 0.225 + slack + 0.1
            i0 = max(0, int((a - m - self.x0) / STEP)); i1 = min(self.nx, int((c_ - self.x0 + m) / STEP) + 2)
            j0 = max(0, int((b - m - self.y0) / STEP)); j1 = min(self.ny, int((d_ - self.y0 + m) / STEP) + 2)
            if i0 >= i1 or j0 >= j1:
                return None
            xx, yy = X[j0:j1, i0:i1], Y[j0:j1, i0:i1]
            d = np.hypot(np.maximum(np.maximum(a - xx, xx - c_), 0), np.maximum(np.maximum(b - yy, yy - d_), 0))
            c = np.where(inb[j0:j1, i0:i1], 0.09, max(own_clr, oc)) + slack
            return (slice(j0, j1), slice(i0, i1)), d, c

        for t in r.tr:
            if t[6] in own: continue
            if t[0] not in tm:
                if max(t[1], t[3]) < self.x0 - 1 or min(t[1], t[3]) > x1 + 1 or max(t[2], t[4]) < self.y0 - 1 or min(t[2], t[4]) > y1 + 1: continue
                f = field(t[1], t[2], t[3], t[4], t[5] / 2, nc.get(t[6], 0.127))
                if f: vm[f[0]] |= f[1] < np.maximum(f[2] - slack + 0.005, 0.23) + VR[f[0]]
                continue
            if soft and len(t) > 7 and t[7] and t[6] not in ban: continue
            if max(t[1], t[3]) < self.x0 - 1 or min(t[1], t[3]) > x1 + 1 or max(t[2], t[4]) < self.y0 - 1 or min(t[2], t[4]) > y1 + 1: continue
            f = field(t[1], t[2], t[3], t[4], t[5] / 2, nc.get(t[6], 0.127))
            if f:
                sl, d, c = f
                tm[t[0]][sl] |= d < c + hw[sl]
                vm[sl] |= d < np.maximum(c - slack + 0.005, 0.306 - VR[sl]) + VR[sl]      # 0.2 mm hole clearance for the small vias
        for v in r.vi:
            if v[0] < self.x0 - 1 or v[0] > x1 + 1 or v[1] < self.y0 - 1 or v[1] > y1 + 1: continue
            if soft and len(v) > 4 and v[4] and v[3] not in own and v[3] not in ban: continue
            if v[3] in own:
                # no second via on top of an own one
                f = field(v[0], v[1], v[0], v[1], v[2] / 2, 0.127)
                if f: vm[f[0]] |= f[1] < 0.5
                continue
            f = field(v[0], v[1], v[0], v[1], v[2] / 2, nc.get(v[3], 0.127))
            if f:
                sl, d, c = f
                for ly in LAYERS: tm[ly][sl] |= d < np.maximum(c, 0.2 + 0.1 - v[2] / 2 + 0.02) + hw[sl]
                vm[sl] |= d < np.maximum(c - slack + 0.005, 0.26) + VR[sl]
        for p in r.pd:
            if p[2] < self.x0 - 1 or p[0] > x1 + 1 or p[3] < self.y0 - 1 or p[1] > y1 + 1: continue
            ck = (p[6], round(p[0], 3), round(p[1], 3))
            if ck in r.circ:
                cx, cy, cr = r.circ[ck]; f = field(cx, cy, cx, cy, cr, nc.get(p[4], 0.127))
            else:
                f = rfield(p[0], p[1], p[2], p[3], nc.get(p[4], 0.127))
            if not f: continue
            sl, d, c = f
            if p[4] in own and p[4]:
                vm[sl] |= d < VR[sl] + 0.05
                continue
            for ly in LAYERS:
                if ly in p[5]: tm[ly][sl] |= d < c + hw[sl]
            vm[sl] |= d < c - slack + 0.005 + VR[sl]
        for a, b, c_, d_ in keep:
            f = rfield(a, b, c_, d_, 0.127)
            if f:
                for ly in LAYERS: tm[ly][f[0]] |= f[1] < 0.2
                vm[f[0]] |= f[1] < 0.4
        # small power pours on a signal layer that a crossing track would cut in two
        for ly, (a, b, c_, d_) in LAYER_KEEP:
            f = rfield(a, b, c_, d_, 0.127)
            if f and ly in tm: tm[ly][f[0]] |= f[1] < 0.1
            if f: vm[f[0]] |= f[1] < 0.3      # a via through the pour leaves a hole that can isolate a cap
        self.tm, self.vm = [tm[ly] for ly in LAYERS], vm

    def cell(self, x, y):
        return int(round((x - self.x0) / STEP)), int(round((y - self.y0) / STEP))

    def pt(self, i, j):
        return (round(self.x0 + i * STEP, 4), round(self.y0 + j * STEP, 4))

    def astar(self, src, dst, via_cost=30.0, turn=3.0, maxpop=1500000, lcost=(1.0, 1.0, 1.0, 1.0), pen=None, vpen=None, soft_cost=float(__import__('os').environ.get('SNET_SOFT', '10')), hw_=1.4):
        # src / dst: (i, j, [layer indexes])
        tm, vm, nx, ny = self.tm, self.vm, self.nx, self.ny
        gi, gj, gl = dst
        def h(i, j):
            dx, dy = abs(i - gi), abs(j - gj)
            return (max(dx, dy) + (S2 - 1) * min(dx, dy)) * hw_
        best = {}; prev = {}; pq = []
        for l in src[2]:
            s = (l, src[0], src[1], 8); best[s] = 0.0; pq.append((h(src[0], src[1]), 0.0, s))
        heapq.heapify(pq); pops = 0
        while pq:
            f, g, s = heapq.heappop(pq)
            if best.get(s, 1e18) < g - 1e-9: continue
            l, i, j, d = s
            if i == gi and j == gj and l in gl:
                out = [(l, i, j)]
                while s in prev:
                    s = prev[s]; out.append(s[:3])
                out.reverse(); return out
            pops += 1
            if pops > maxpop: self.why = 'limit %d' % pops; return None
            m = tm[l]
            for nd in (range(8) if d == 8 else (d, (d + 1) % 8, (d - 1) % 8)):
                a, b = i + DIRS[nd][0], j + DIRS[nd][1]
                if a < 0 or b < 0 or a >= nx or b >= ny: continue
                if m[b, a] and not (a == gi and b == gj): continue
                ng = g + (S2 if nd % 2 else 1.0) * lcost[l] + (turn if (d != 8 and nd != d) else 0.0)
                if pen is not None and pen[l][b, a]: ng += soft_cost
                ns = (l, a, b, nd)
                if ng < best.get(ns, 1e18) - 1e-9:
                    best[ns] = ng; prev[ns] = s; heapq.heappush(pq, (ng + h(a, b), ng, ns))
            if d != 8 and not vm[j, i]:
                for l2 in range(4):
                    if l2 == l or tm[l2][j, i]: continue
                    ns = (l2, i, j, 8); ng = g + via_cost + (60.0 if (vpen is not None and vpen[j, i]) else 0.0)
                    if ng < best.get(ns, 1e18) - 1e-9:
                        best[ns] = ng; prev[ns] = s; heapq.heappush(pq, (ng + h(i, j), ng, ns))
        self.why = 'exhausted after %d' % pops
        return None


def layers_of(desc):
    if desc.startswith('PTH pad') or desc.startswith('Via'): return [0, 1, 2, 3]
    m = re.search(r' on ([A-Za-z0-9]+\.Cu)', desc)
    return [LAYERS.index(m.group(1))] if m and m.group(1) in LAYERS else []


def emit(win, path, a_xy, b_xy, net, lid, items):
    # path cells -> tracks and vias (nm), with exact end connectors and width by region
    FM = pcbnew.FromMM
    tr, vi = [], []
    def seg(l, p, q, w):
        if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6: return
        tr.append([LAYERS[l], p[0], p[1], q[0], q[1], w, net[0]])
    def conn(l, exact, g):
        # exact pad point to grid point with axis legs
        mid = (g[0], exact[1])
        seg(l, exact, mid, 0.1 if inside(exact) else 0.127); seg(l, mid, g, 0.1 if inside(g) else 0.127)
    def inside(p):
        return any(b[0] + 0.07 < p[0] < b[2] - 0.07 and b[1] + 0.07 < p[1] < b[3] - 0.07 for b in BOXES)
    conn(path[0][0], a_xy, win.pt(path[0][1], path[0][2]))
    k = 0
    while k < len(path) - 1:
        l, i, j = path[k]; l2, i2, j2 = path[k + 1]
        if l2 != l:
            p = win.pt(i, j); vi.append([p[0], p[1], 0.4 if in40(p[0], p[1]) else 0.45, net[0]]); k += 1; continue
        d = (i2 - i, j2 - j); p = win.pt(i, j); q = win.pt(i2, j2); w = 0.1 if (inside(p) and inside(q)) else 0.127; e = k + 1
        while e < len(path) - 1 and path[e + 1][0] == l and (path[e + 1][1] - path[e][1], path[e + 1][2] - path[e][2]) == d:
            q2 = win.pt(path[e + 1][1], path[e + 1][2]); w2 = 0.1 if (inside(q) and inside(q2)) else 0.127
            if w2 != w: break
            q = q2; e += 1
        seg(l, p, q, w); k = e
    conn(path[-1][0], b_xy, win.pt(path[-1][1], path[-1][2]))
    for t in tr:
        items.append(['PCB_TRACK', net[1], lid[t[0]], FM(t[1]), FM(t[2]), FM(t[3]), FM(t[4]), FM(t[5]), 0])
    for v in vi:
        items.append(['PCB_VIA', net[1], lid['F.Cu'], FM(v[0]), FM(v[1]), FM(v[0]), FM(v[1]), FM(v[2]), FM(0.2)])
    return tr, vi


def main():
    board, drcj, out = sys.argv[1:4]
    only = set(sys.argv[4].split(',')) if len(sys.argv) > 4 and sys.argv[4] != '-' else None
    margin = float(sys.argv[5]) if len(sys.argv) > 5 else 8.0
    skip = re.compile(r'^(DDR_|FFC_D1_)')
    r = RT(board)
    r.circ = {}
    for f in r.b.GetFootprints():
        for p in f.Pads():
            if p.GetShape(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu) == pcbnew.PAD_SHAPE_CIRCLE:
                bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu).x) / 2)
    print('round pads', len(r.circ), flush=True)
    nc = {k.split('/')[-1]: v for k, v in json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/nc.json')).items()}
    nc.pop('AUD_DAC_LRCK', None); nc['STM32_DAC1_OUT1'] = 0.31
    lid = {ly: r.b.GetLayerID(ly) for ly in LAYERS}
    keep = []
    for z in r.b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
            bb = z.GetBoundingBox(); keep.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
    # keep-out areas that live inside footprints (connector bodies and the like), on their own layers only
    for f in r.b.GetFootprints():
        for z in f.Zones():
            if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
                bb = z.GetBoundingBox(); bx = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
                for l_ in z.GetLayerSet().Seq():
                    if r.b.GetLayerName(l_) in LAYERS and (r.b.GetLayerName(l_), bx) not in LAYER_KEEP: LAYER_KEEP.append((r.b.GetLayerName(l_), bx))
    e = r.b.GetBoardEdgesBoundingBox(); ex0, ey0, ex1, ey1 = mm(e.GetX()), mm(e.GetY()), mm(e.GetRight()), mm(e.GetBottom())
    keep += [(ex0 - 5, ey0 - 5, ex0 + 0.3, ey1 + 5), (ex1 - 0.3, ey0 - 5, ex1 + 5, ey1 + 5), (ex0 - 5, ey0 - 5, ex1 + 5, ey0 + 0.3), (ex0 - 5, ey1 - 0.3, ex1 + 5, ey1 + 5)]
    jobs = []
    for u in json.load(open(drcj))['unconnected_items']:
        a, b = u['items'][0], u['items'][1]
        full = re.search(r'\[([^\]]+)\]', a['description']).group(1); short = full.split('/')[-1]
        if skip.match(short) or (only and short not in only): continue
        la, lb = layers_of(a['description']), layers_of(b['description'])
        if not la or not lb: continue
        pa, pb = (a['pos']['x'], a['pos']['y']), (b['pos']['x'], b['pos']['y'])
        jobs.append((math.hypot(pa[0] - pb[0], pa[1] - pb[1]), short, full, pa, la, pb, lb))
    prio = [l.strip() for l in open(sys.argv[6])] if len(sys.argv) > 6 else []
    rank = {n: k for k, n in enumerate(prio)}
    jobs.sort(key=lambda j: (rank.get(j[1], 1e9), j[0]))
    failed = []
    RIP = len(sys.argv) > 8
    RIPALL = bool(__import__('os').environ.get('SNET_RIPALL'))
    LOCAL = bool(__import__('os').environ.get('SNET_LOCAL'))
    removed = []
    prot = re.compile(r'(GTP|BP_C2C_|BP_RS485_A$|DDR_|FFC_D)')
    linesA = collections.defaultdict(list)
    if RIP:
        import pcbnew as _p
        old = collections.Counter(tuple(k) for k in json.load(open(sys.argv[7])))
        key = lambda t: (t.GetClass(), t.GetNetname(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                         t.GetWidth(_p.F_Cu) if t.GetClass() == 'PCB_VIA' else t.GetWidth(), t.GetDrill() if t.GetClass() == 'PCB_VIA' else 0)
        # rip-all mode: every ordinary signal net is fair game, whoever routed it. a ripped net loses all its
        # copper and is rebuilt pad to pad along a minimum spanning tree. buses, pairs, power and analog stay
        padsof = collections.defaultdict(list)
        for p in r.pd:
            if p[4]: padsof[p[4]].append((((p[0] + p[2]) / 2, (p[1] + p[3]) / 2), [0, 1, 2, 3] if len(p[5]) > 2 else [LAYERS.index(l) for l in p[5] if l in LAYERS]))
        hard = re.compile(r'(^GND|^\+|GTP|C2C|RS485_[AB]$|DDR_|VTT|VREF|FFC_|QSPI|USB|_[PN]$|[TR]X[PN]$|[TR]D_?[PN]$|CAN[HL]|REFCLK|_XO$|_XI$|AUD_DAC_L|AUD_DAC_R|DAC1|VCAP|VDD|VBUS|VBAT|AVDD|_1V8|_3V3|_1V2|_1V0|^FB_|^PG_|unconnected|^$)')
        wide = {t[6] for t in r.tr if t[5] > 0.2}
        XHARD = re.compile(__import__('os').environ['SNET_HARD']) if __import__('os').environ.get('SNET_HARD') else None
        ripnets = {n_ for n_, pp in padsof.items() if 2 <= len(pp) <= 8 and all(q[1] for q in pp) and not hard.search(n_) and n_ not in wide and (n_ not in nc or nc[n_] <= 0.14) and not (XHARD and XHARD.search(n_))}
        def mst(n_):
            pp = padsof[n_]; inn = [0]; out_ = list(range(1, len(pp))); ed = []
            while out_:
                d_, a_i, b_i = min((math.hypot(pp[a][0][0] - pp[b_][0][0], pp[a][0][1] - pp[b_][0][1]), a, b_) for a in inn for b_ in out_)
                ed.append((pp[a_i][0], pp[a_i][1], pp[b_i][0], pp[b_i][1])); inn.append(b_i); out_.remove(b_i)
            return ed
        it = iter(r.tr); iv = iter(r.vi)
        for t in r.b.GetTracks():
            k = key(t); new = old[k] <= 0
            if not new: old[k] -= 1
            e = next(iv) if t.Type() == _p.PCB_VIA_T else next(it)
            nm_ = e[3 if t.Type() == _p.PCB_VIA_T else 6]
            e.append(bool(nm_ in ripnets) if RIPALL else bool(new and not prot.search(nm_)))
            e.append(True)      # came from the board file (can be cut and repaired locally)
        for u in json.load(open(sys.argv[8]))['unconnected_items']:
            a_, b_ = u['items'][0], u['items'][1]
            sh = re.search(r'\[([^\]]+)\]', a_['description']).group(1).split('/')[-1]
            la_, lb_ = layers_of(a_['description']), layers_of(b_['description'])
            if la_ and lb_: linesA[sh].append(((a_['pos']['x'], a_['pos']['y']), la_, (b_['pos']['x'], b_['pos']['y']), lb_))
        full_of = {k: v.GetNetname() for k, v in r.nets.items()}
    ripped = set(); res = collections.defaultdict(list); done = fail = 0; t0 = time.time()
    def route(short, full, pa, la, pb, lb, soft, ban=()):
        for mg in (margin, margin * 2.5):
            box = (min(pa[0], pb[0]) - mg, min(pa[1], pb[1]) - mg, max(pa[0], pb[0]) + mg, max(pa[1], pb[1]) + mg)
            box = (max(box[0], ex0), max(box[1], ey0), min(box[2], ex1), min(box[3], ey1))
            w = Win(r, box, {short}, nc, nc.get(short, 0.127), keep)
            ca, cb = w.cell(*pa), w.cell(*pb)
            if not soft:
                # quick try each way (a search from a boxed-in end stops at once), then a long one
                path = w.astar((ca[0], ca[1], la), (cb[0], cb[1], lb), maxpop=300000)
                if not path and not w.why.startswith('exhausted'):
                    path = w.astar((cb[0], cb[1], lb), (ca[0], ca[1], la), maxpop=300000)
                    if path: path = path[::-1]
                    elif w.why.startswith('exhausted'): w.why = 'far end ' + w.why
                    else: path = w.astar((ca[0], ca[1], la), (cb[0], cb[1], lb), maxpop=LONG, hw_=2.0)
            else:
                wh = Win(r, box, {short}, nc, nc.get(short, 0.127), keep, soft=True, ban=ban)
                # start from the far end first: that is usually the boxed-in one, and the search stays small
                path = wh.astar((cb[0], cb[1], lb), (ca[0], ca[1], la), pen=w.tm, vpen=w.vm, maxpop=int(__import__('os').environ.get('SNET_SOFTPOP', '700000')))
                if path: path = path[::-1]
                elif not wh.why.startswith('exhausted'):
                    path = wh.astar((ca[0], ca[1], la), (cb[0], cb[1], lb), pen=w.tm, vpen=w.vm, maxpop=int(__import__('os').environ.get('SNET_SOFTPOP', '700000')))
                w.why = getattr(wh, 'why', '')
            route.why = getattr(w, 'why', '')
            if path:
                items = []
                tr, vi = emit(w, path, pa, pb, (short, full), lid, items)
                return tr, vi, items
        return None
    def hits(tr, vi, short):
        nets = set()
        for t in r.tr:
            if len(t) > 7 and t[7] and t[6] != short:
                for n in tr:
                    if n[0] == t[0] and r.sseg((n[1], n[2], n[3], n[4]), t[1:5]) < (n[5] + t[5]) / 2 + 0.16: nets.add(t[6]); break
                else:
                    for v in vi:
                        if r.pseg(v[0], v[1], *t[1:5]) < v[2] / 2 + t[5] / 2 + 0.16: nets.add(t[6]); break
        for o in r.vi:
            if len(o) > 4 and o[4] and o[3] != short:
                if any(math.hypot(o[0] - v[0], o[1] - v[1]) < (o[2] + v[2]) / 2 + 0.2 for v in vi) or any(r.pseg(o[0], o[1], n[1], n[2], n[3], n[4]) < o[2] / 2 + n[5] / 2 + 0.16 for n in tr): nets.add(o[3])
        return nets
    def hit_items(tr, vi, short):
        ct, cv = [], []
        for t in r.tr:
            if len(t) > 7 and t[7] and t[6] != short:
                if any(n[0] == t[0] and r.sseg((n[1], n[2], n[3], n[4]), t[1:5]) < (n[5] + t[5]) / 2 + 0.16 for n in tr) or any(r.pseg(v[0], v[1], *t[1:5]) < v[2] / 2 + t[5] / 2 + 0.16 for v in vi): ct.append(t)
        for o in r.vi:
            if len(o) > 4 and o[4] and o[3] != short:
                if any(math.hypot(o[0] - v[0], o[1] - v[1]) < (o[2] + v[2]) / 2 + 0.2 for v in vi) or any(r.pseg(o[0], o[1], n[1], n[2], n[3], n[4]) < o[2] / 2 + n[5] / 2 + 0.16 for n in tr): cv.append(o)
        return ct, cv
    near = lambda a, b: abs(a[0] - b[0]) < 2e-3 and abs(a[1] - b[1]) < 2e-3
    DEPTH = int(__import__('os').environ.get('SNET_DEPTH', '1'))
    def local_repair(short, got, depth=0):
        # cut only the pieces of other nets that are in the way, then rejoin each cut net between its loose ends.
        # returns a note on success, or (None, net to avoid next time)
        ct, cv = hit_items(got[0], got[1], short)
        nets_hit = sorted({t[6] for t in ct} | {v[3] for v in cv})
        if not nets_hit:
            add(got[0], got[1]); res[short].extend(got[2]); return 'routed (soft, no conflict)', None
        if len(nets_hit) > 8: return None, nets_hit[0]
        rm_t, rm_v = list(ct), list(cv)
        for v in cv:
            for t in r.tr:
                if t[6] == v[3] and (near((t[1], t[2]), v) or near((t[3], t[4]), v)) and not any(t is q for q in rm_t): rm_t.append(t)
        for q in rm_t:
            if len(q) < 9: return None, q[6]
        for q in rm_v:
            if len(q) < 6: return None, q[3]
        snap = (list(r.tr), list(r.vi), {k: list(v) for k, v in res.items()}, len(removed))
        idt = {id(q) for q in rm_t}; idv = {id(q) for q in rm_v}
        r.tr = [t for t in r.tr if id(t) not in idt]; r.vi = [v for v in r.vi if id(v) not in idv]
        add(got[0], got[1]); res[short].extend(got[2])
        def undo():
            r.tr, r.vi = snap[0], snap[1]; res.clear(); res.update(snap[2]); del removed[snap[3]:]
        for y in nets_hit:
            anchors = {}
            for t in rm_t:
                if t[6] != y: continue
                for pt in ((t[1], t[2]), (t[3], t[4])):
                    ls = None
                    if any(v[3] == y and near(v, pt) for v in r.vi): ls = [0, 1, 2, 3]
                    elif any(tt[6] == y and tt[0] == t[0] and (near((tt[1], tt[2]), pt) or near((tt[3], tt[4]), pt)) for tt in r.tr): ls = [LAYERS.index(t[0])]
                    else:
                        for p in r.pd:
                            if p[4] == y and p[0] - 0.01 <= pt[0] <= p[2] + 0.01 and p[1] - 0.01 <= pt[1] <= p[3] + 0.01 and (len(p[5]) > 2 or t[0] in p[5]):
                                ls = [0, 1, 2, 3] if len(p[5]) > 2 else [LAYERS.index(t[0])]; pt = ((p[0] + p[2]) / 2, (p[1] + p[3]) / 2); break
                    if ls: anchors[(round(pt[0], 3), round(pt[1], 3))] = ls
            pts = list(anchors.items())
            if len(pts) < 2: undo(); return None, y
            inn = [0]; rest = list(range(1, len(pts)))
            while rest:
                d_, a_i, b_i = min((math.hypot(pts[a][0][0] - pts[b_][0][0], pts[a][0][1] - pts[b_][0][1]), a, b_) for a in inn for b_ in rest)
                g2 = route(y, full_of.get(y, y), pts[a_i][0], pts[a_i][1], pts[b_i][0], pts[b_i][1], False)
                if g2:
                    add(g2[0], g2[1]); res[y].extend(g2[2])
                else:
                    # the cut net cannot get back on its own: let it push others aside in turn, one level deep
                    ok2 = False
                    if depth < DEPTH:
                        g3 = route(y, full_of.get(y, y), pts[a_i][0], pts[a_i][1], pts[b_i][0], pts[b_i][1], True, {short})
                        if g3:
                            m2, _ = local_repair(y, g3, depth + 1); ok2 = bool(m2)
                    if not ok2: undo(); return None, y
                inn.append(b_i); rest.remove(b_i)
        FM = pcbnew.FromMM
        for t in rm_t: removed.append(['PCB_TRACK', full_of.get(t[6], t[6]), lid[t[0]], FM(t[1]), FM(t[2]), FM(t[3]), FM(t[4])])
        for v in rm_v: removed.append(['PCB_VIA', full_of.get(v[3], v[3]), 0, FM(v[0]), FM(v[1]), FM(v[0]), FM(v[1])])
        return 'routed after cutting and rejoining %s' % ' '.join(nets_hit), None
    def add(tr, vi):
        for t in tr: t.append(True)
        for v in vi: v.append(True)
        r.tr += tr; r.vi += vi
    for dist, short, full, pa, la, pb, lb in jobs:
        if RIPALL and short in ripped:
            print('%-16s %6.1f mm rebuilt with its net' % (short, dist), flush=True); continue
        got = route(short, full, pa, la, pb, lb, False); note = 'routed'
        if got:
            add(got[0], got[1]); res[short] += got[2]
        elif RIP:
            why0 = route.why; ban = set(); note = ''
            for attempt in range(int(__import__('os').environ.get('SNET_TRIES', '4'))):
                got = route(short, full, pa, la, pb, lb, True, ban)
                if not got:
                    note = note or 'NO PATH (%s; soft: %s)' % (why0, route.why); break
                if LOCAL:
                    msg, avoid = local_repair(short, got)
                    if msg: note = msg; break
                    got = None; note = 'NO PATH (cut of %s could not be rejoined)' % avoid; ban.add(avoid); continue
                hit = hits(got[0], got[1], short)
                if not hit:
                    add(got[0], got[1]); res[short] += got[2]; note = 'routed (soft, no conflict)'; break
                if len(hit) > 5:
                    got = None; note = 'NO PATH (would rip %d nets)' % len(hit); ban |= set(sorted(hit)[:2]); continue
                snap = (list(r.tr), list(r.vi), {k: list(v) for k, v in res.items()}, set(ripped))
                r.tr = [t for t in r.tr if not (len(t) > 7 and t[7] and t[6] in hit)]
                r.vi = [v for v in r.vi if not (len(v) > 4 and v[4] and v[3] in hit)]
                add(got[0], got[1]); res[short] += got[2]; okall = True; badnet = None
                for y in sorted(hit):
                    res[y] = []; ripped.add(y)
                    ylines = mst(y) if RIPALL else linesA.get(y)
                    if not ylines: okall = False; badnet = y; break
                    for qa, qla, qb, qlb in ylines:
                        g2 = route(y, full_of.get(y, y), qa, qla, qb, qlb, False)
                        if not g2: okall = False; badnet = y; break
                        add(g2[0], g2[1]); res[y] += g2[2]
                    if not okall: break
                if okall:
                    note = 'routed after ripping and re-routing %s' % ' '.join(sorted(hit)); break
                r.tr, r.vi = snap[0], snap[1]; res.clear(); res.update(snap[2]); ripped.clear(); ripped.update(snap[3])
                got = None; note = 'NO PATH (rip of %s could not be re-routed)' % ' '.join(sorted(hit)); ban.add(badnet)
        else:
            note = 'NO PATH (%s)' % route.why
        ok = bool(got)
        done += ok; fail += not ok
        if not ok and short not in failed: failed.append(short)
        print('%-16s %6.1f mm %s' % (short, dist, note), flush=True)
    json.dump(sorted(ripped), open(out + '.ripped', 'w'))
    json.dump(removed, open(out + '.removed', 'w'))
    json.dump(res, open(out, 'w')); open(out + '.fail', 'w').write(''.join(n + '\n' for n in failed))
    print('routed %d lines, failed %d, %.0f s' % (done, fail, time.time() - t0))


if __name__ == '__main__':
    main()
