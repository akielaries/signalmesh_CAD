import collections, ctypes, json, math, os, re, sys, time
import numpy as np
import pcbnew
import snet
from snet import Win, LAYERS, LAYER_KEEP, emit
from rt import RT
# negotiated rip-up router for one window: every movable net that lives wholly inside the window is removed and
# all of them are routed again together. nets may overlap at a price that grows each round, until none do
# usage: pf.py board drc.json out.json x0 y0 x1 y1 [extra nets]
mm = pcbnew.ToMM
lib = ctypes.CDLL(os.path.dirname(os.path.abspath(__file__)) + '/astar.so')
lib.astar.restype = ctypes.c_int
P = ctypes.POINTER
def c_astar(tm, vm, cost, vcost, src, gi, gj, gl, via_cost, turn, maxpop):
    ny, nx = vm.shape; s = np.ascontiguousarray(np.array(src, np.int32).ravel()); out = np.zeros(3 * 20000, np.int32)
    n = lib.astar(nx, ny, tm.ctypes.data_as(P(ctypes.c_uint8)), vm.ctypes.data_as(P(ctypes.c_uint8)), cost.ctypes.data_as(P(ctypes.c_float)),
                  vcost.ctypes.data_as(P(ctypes.c_float)), len(src), s.ctypes.data_as(P(ctypes.c_int)), gi, gj, sum(1 << l for l in gl),
                  ctypes.c_float(via_cost), ctypes.c_float(turn), ctypes.c_float(1.15), maxpop, out.ctypes.data_as(P(ctypes.c_int)), 20000)
    if n < 0: return None
    return [tuple(int(v) for v in out[3 * k:3 * k + 3]) for k in range(n)][::-1]
def disk(rad):
    k = int(rad); return [(a, b) for a in range(-k, k + 1) for b in range(-k, k + 1) if a * a + b * b <= rad * rad]
VIA_COST = float(os.environ.get('PF_VIA', '25'))
D_TT = (disk(1.5), disk(2.5)); D_VT = (disk(3.65), disk(4.3)); D_VV = (disk(5.4), disk(5.9))

def main():
    board, drcj, out = sys.argv[1:4]; x0, y0, x1, y1 = map(float, sys.argv[4:8])
    extra = set(sys.argv[8].split(',')) if len(sys.argv) > 8 and sys.argv[8] != '-' else set()
    ITERS = int(os.environ.get('PF_ITERS', '40')); LOCK = set(os.environ.get('PF_LOCK', '').split(','))
    r = RT(board); r.circ = {}
    for f in r.b.GetFootprints():
        for p in f.Pads():
            ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
                bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
    nc = {k.split('/')[-1]: v for k, v in json.load(open('/tmp/claude-1000/s/808217834692/scratchpad/nc.json')).items()}
    nc.pop('AUD_DAC_LRCK', None); nc['STM32_DAC1_OUT1'] = 0.31
    lid = {ly: r.b.GetLayerID(ly) for ly in LAYERS}
    keep = []
    for z in r.b.Zones():
        if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
            bb = z.GetBoundingBox(); keep.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
    for f in r.b.GetFootprints():
        for z in f.Zones():
            if z.GetIsRuleArea() and (z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()):
                bb = z.GetBoundingBox(); bx = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
                for l_ in z.GetLayerSet().Seq():
                    if r.b.GetLayerName(l_) in LAYERS and (r.b.GetLayerName(l_), bx) not in LAYER_KEEP: LAYER_KEEP.append((r.b.GetLayerName(l_), bx))
    e = r.b.GetBoardEdgesBoundingBox(); ex0, ey0, ex1, ey1 = mm(e.GetX()), mm(e.GetY()), mm(e.GetRight()), mm(e.GetBottom())
    keep += [(ex0 - 5, ey0 - 5, ex0 + 0.3, ey1 + 5), (ex1 - 0.3, ey0 - 5, ex1 + 5, ey1 + 5), (ex0 - 5, ey0 - 5, ex1 + 5, ey0 + 0.3), (ex0 - 5, ey1 - 0.3, ex1 + 5, ey1 + 5)]
    padsof = collections.defaultdict(list)
    for p in r.pd:
        if p[4]:
            ck = (p[6], round(p[0], 3), round(p[1], 3)); c = r.circ[ck][:2] if ck in r.circ else ((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)
            padsof[p[4]].append((c, [0, 1, 2, 3] if len(p[5]) > 2 else [LAYERS.index(l) for l in p[5] if l in LAYERS], p))
    hard = re.compile(r'(^GND|^\+|GTP|C2C|RS485_[AB]$|DDR_|VTT|VREF|FFC_|QSPI|USB|_[PN]$|[TR]X[PN]$|[TR]D_?[PN]$|CAN[HL]|REFCLK|_XO$|_XI$|AUD_DAC_L|AUD_DAC_R|DAC1|VCAP|VDD|VBUS|VBAT|AVDD|_1V8|_3V3|_1V2|_1V0|^FB_|^PG_|unconnected|^$)')
    XH = re.compile(os.environ['PF_HARD']) if os.environ.get('PF_HARD') else None
    wide = {t[6] for t in r.tr if t[5] > 0.2}
    inwin = lambda x, y: x0 + 0.6 < x < x1 - 0.6 and y0 + 0.6 < y < y1 - 0.6
    drc_pairs = collections.defaultdict(list)
    for u in json.load(open(drcj))['unconnected_items']:
        a_, b_ = u['items'][0], u['items'][1]
        drc_pairs[re.search(r'\[([^\]]+)\]', a_['description']).group(1).split('/')[-1]].append(((a_['pos']['x'], a_['pos']['y'], snet.layers_of(a_['description'])), (b_['pos']['x'], b_['pos']['y'], snet.layers_of(b_['description']))))
    near = lambda ax, ay, bx, by: abs(ax - bx) < 3e-3 and abs(ay - by) < 3e-3
    groups = {}; removed = []; RMT = []; RMV = []; rip = []; SPLIT = {}; was_open = set(); skipped_open = []
    cand_nets = {t[6] for t in r.tr if inwin(t[1], t[2]) or inwin(t[3], t[4])} | {n_ for n_, pp in padsof.items() if any(inwin(*q[0]) for q in pp)}
    for n_ in sorted(cand_nets):
        if n_ not in extra and (hard.search(n_) or n_ in wide or nc.get(n_, 0.127) > 0.14 or (XH and XH.search(n_)) or n_ in LOCK): continue
        if not n_ or n_ not in padsof: continue
        # a track that crosses the window edge is split there: the outside part stays, the inside part can move
        for t in [t for t in r.tr if t[6] == n_ and t[0] in LAYERS and inwin(t[1], t[2]) != inwin(t[3], t[4])]:
            (ix, iy), (ox, oy) = ((t[1], t[2]), (t[3], t[4])) if inwin(t[1], t[2]) else ((t[3], t[4]), (t[1], t[2]))
            lo, hi = 0.0, 1.0                 # parameter from the outside end towards the inside end
            for _ in range(40):
                mid = (lo + hi) / 2
                if inwin(ox + (ix - ox) * mid, oy + (iy - oy) * mid): hi = mid
                else: lo = mid
            L_ = math.hypot(ix - ox, iy - oy); u_ = min(1.0, hi + 0.02 / max(L_, 1e-6))
            if (1 - u_) * L_ < 0.3: continue                      # too little inside to be worth a cut
            px, py = round(ox + (ix - ox) * u_, 4), round(oy + (iy - oy) * u_, 4)
            inside = [t[0], px, py, ix, iy, t[5], t[6]]; outside = [t[0], ox, oy, px, py, t[5], t[6]]
            k_ = next(k for k, q in enumerate(r.tr) if q is t); r.tr[k_:k_ + 1] = [outside, inside]; SPLIT[id(inside)] = (t, outside, inside)
        tin = [t for t in r.tr if t[6] == n_ and t[0] in LAYERS and inwin(t[1], t[2]) and inwin(t[3], t[4])]
        tout = [t for t in r.tr if t[6] == n_ and not (t[0] in LAYERS and inwin(t[1], t[2]) and inwin(t[3], t[4]))]
        vin = [v for v in r.vi if v[3] == n_ and inwin(v[0], v[1])]
        if any(t[0] not in LAYERS for t in r.tr if t[6] == n_ and (inwin(t[1], t[2]) or inwin(t[3], t[4]))): continue      # copper on a plane layer: leave the net alone
        # terminals: pads in the window and the inside ends of copper that stays
        terms = []                      # (x, y, [layers])
        for c, ls, p in padsof[n_]:
            if inwin(*c) and ls: terms.append((c[0], c[1], ls, p))
        for t in tout:
            for (x, y) in ((t[1], t[2]), (t[3], t[4])):
                if inwin(x, y) and t[0] in LAYERS: terms.append((x, y, [LAYERS.index(t[0])], None))
        for v in r.vi:
            if v[3] == n_ and not inwin(v[0], v[1]): pass
        # union-find over removed items and terminals
        par = {}; alias = {}
        def find(a):
            while par.setdefault(a, a) != a:
                par[a] = par[par[a]]; a = par[a]
            return a
        def uni(a, b): par[find(a)] = find(b)
        def touch_term(x, y, l):
            out_ = []
            for k, (tx, ty, ls, p) in enumerate(terms):
                if l is not None and l not in ls: continue
                if p is not None:
                    if p[0] - 0.045 <= x <= p[2] + 0.045 and p[1] - 0.045 <= y <= p[3] + 0.045: out_.append(k)    # a track end overlaps the pad by its half width
                elif near(x, y, tx, ty): out_.append(k)
            return out_
        for k, t in enumerate(tin):
            l = LAYERS.index(t[0])
            for (x, y) in ((t[1], t[2]), (t[3], t[4])):
                for q in touch_term(x, y, l): uni(('t', k), ('T', q))
                for k2, t2 in enumerate(tin):
                    if k2 != k and t2[0] == t[0] and r.pseg(x, y, *t2[1:5]) < t2[5] / 2 - 0.005: uni(('t', k), ('t', k2))
                for k2, v in enumerate(vin):
                    if math.hypot(x - v[0], y - v[1]) < v[2] / 2 - 0.01: uni(('t', k), ('v', k2))
        # t-junctions with copper that stays: a removed end on the body of a kept track, or a kept end on a removed body
        for k, t in enumerate(tin):
            l = LAYERS.index(t[0])
            for (x, y) in ((t[1], t[2]), (t[3], t[4])):
                for t2 in tout:
                    if t2[0] == t[0] and r.pseg(x, y, *t2[1:5]) < t2[5] / 2 - 0.005 and not touch_term(x, y, l):
                        terms.append((x, y, [l], None)); uni(('t', k), ('T', len(terms) - 1))
        for q, (tx, ty, ls, p) in enumerate(terms):
            if p is None:
                for k, t in enumerate(tin):
                    if LAYERS.index(t[0]) == ls[0] and r.pseg(tx, ty, *t[1:5]) < t[5] / 2 - 0.005: uni(('T', q), ('t', k))
                for k2, v in enumerate(vin):
                    if math.hypot(tx - v[0], ty - v[1]) < v[2] / 2 - 0.01: uni(('T', q), ('v', k2))
            else:
                # a pad also holds any removed track that crosses it
                for k, t in enumerate(tin):
                    if LAYERS.index(t[0]) in ls and r.pseg((p[0] + p[2]) / 2, (p[1] + p[3]) / 2, *t[1:5]) < 0.03: uni(('T', q), ('t', k))
        # a via that sits on the body of a track, removed or kept
        for k2, v in enumerate(vin):
            for k, t in enumerate(tin):
                if r.pseg(v[0], v[1], *t[1:5]) < t[5] / 2 + 0.02: uni(('v', k2), ('t', k))
            for t2 in tout:
                if t2[0] in LAYERS and r.pseg(v[0], v[1], *t2[1:5]) < t2[5] / 2 + 0.02 and not touch_term(v[0], v[1], LAYERS.index(t2[0])):
                    terms.append((v[0], v[1], [LAYERS.index(t2[0])], None)); uni(('v', k2), ('T', len(terms) - 1))
        for k2, v in enumerate(vin):
            for q in touch_term(v[0], v[1], None): uni(('v', k2), ('T', q))
            for k3, v3 in enumerate(vin):
                if k3 > k2 and near(v[0], v[1], v3[0], v3[1]): uni(('v', k2), ('v', k3))
        # terminals that touch each other directly (a kept track ending on a pad) are one node
        for q, (tx, ty, ls, p) in enumerate(terms):
            if p is None:
                for q2 in touch_term(tx, ty, ls[0]):
                    if q2 != q and terms[q2][3] is not None: alias[q] = q2; uni(('T', q), ('T', q2))
        # open pairs from the drc report tie two islands together
        pairs_ok = True; npairs = 0
        def locate(x, y, ls):
            for q, (tx, ty, tl, p) in enumerate(terms):
                if p is not None and p[0] - 0.01 <= x <= p[2] + 0.01 and p[1] - 0.01 <= y <= p[3] + 0.01: return ('T', q)
            best_ = None
            for k, t in enumerate(tin):
                d = r.pseg(x, y, *t[1:5])
                if d < 0.02 and (not ls or LAYERS.index(t[0]) in ls): return ('t', k)
            for k, v in enumerate(vin):
                if math.hypot(x - v[0], y - v[1]) < 0.02: return ('v', k)
            if inwin(x, y) and ls:
                terms.append((x, y, list(ls), None)); return ('T', len(terms) - 1)
            return None
        for (pa_, pb_) in drc_pairs.get(n_, []):
            la_, lb_ = locate(*pa_), locate(*pb_)
            if la_ is None or lb_ is None: pairs_ok = False; continue
            uni(la_, lb_); npairs += 1
        if drc_pairs.get(n_) and not npairs:
            skipped_open.append(n_)
        comp = collections.defaultdict(set)
        for q in range(len(terms)): comp[find(('T', q))].add(q)
        gl = []
        for root, qs in comp.items():
            # drop terminals that sit on the same spot and layer
            uq = []
            for q in sorted({alias.get(q_, q_) for q_ in qs}):
                if not any(near(terms[q][0], terms[q][1], terms[u][0], terms[u][1]) and set(terms[q][2]) & set(terms[u][2]) for u in uq): uq.append(q)
            if len(uq) >= 2: gl.append([(terms[q][0], terms[q][1], terms[q][2]) for q in uq])
        if n_ in os.environ.get('PF_DEBUG', '').split(','):
            print('dbg', n_, 'terms', [(round(t_[0], 3), round(t_[1], 3), t_[2], t_[3] is not None) for t_ in terms], flush=True)
            cc = collections.defaultdict(list)
            for k, t in enumerate(tin): cc[find(('t', k))].append((t[0], t[1], t[2], t[3], t[4]))
            for k, v in enumerate(vin): cc[find(('v', k))].append(('via', v[0], v[1]))
            for root, its in cc.items(): print('dbg  comp', root, [q for q in range(len(terms)) if find(('T', q)) == root], its[:40], flush=True)
        if not tin and not vin and not npairs: continue
        if not gl: continue
        groups[n_] = gl; rip.append(n_)
        if npairs: was_open.add(n_)
        FM = pcbnew.FromMM
        for t in tin: removed.append(['PCB_TRACK', r.nets[n_].GetNetname(), r.b.GetLayerID(t[0]), FM(t[1]), FM(t[2]), FM(t[3]), FM(t[4])])
        for v in vin: removed.append(['PCB_VIA', r.nets[n_].GetNetname(), 0, FM(v[0]), FM(v[1]), FM(v[0]), FM(v[1])])
        RMT.extend(tin); RMV.extend(vin)
    rs = set(rip)
    print('window', (x0, y0, x1, y1), 'movable nets', len(rip), 'open ones in play', sorted(was_open), 'open but not solvable here', skipped_open, flush=True)
    json.dump(removed, open(out + '.removed', 'w'))
    full_of = {k: v.GetNetname() for k, v in r.nets.items()}
    idt = {id(t) for t in RMT}; idv = {id(v) for v in RMV}; keepback = []
    r.tr = [t for t in r.tr if id(t) not in idt]; r.vi = [v for v in r.vi if id(v) not in idv]
    box = (x0, y0, x1, y1); wins = {}; t0 = time.time()
    # a cut end that sits between copper that stays has no room to start from: give back the removed pieces that
    # lead away from it, one by one, until the end is in the open
    FMm = pcbnew.FromMM; back = 0; keepv = []; KEEPFAN = set(os.environ.get('PF_KEEPFAN', '').split(','))
    def boxed(w, l, ci, cj):
        # flood on the layer from the cell: boxed if it reaches few cells and no cell where a via fits
        seen = {(ci, cj)}; q = [(ci, cj)]
        while q and len(seen) < 400:
            a, b = q.pop()
            for da, db in snet.DIRS:
                x, y = a + da, b + db
                if (x, y) in seen or not (0 <= x < w.nx and 0 <= y < w.ny) or w.tm[l][y, x]: continue
                if not w.vm[y, x] and (abs(x - ci) > 2 or abs(y - cj) > 2): return False
                seen.add((x, y)); q.append((x, y))
        return len(seen) < 400
    for n_ in rip:
        w = Win(r, box, {n_}, nc, nc.get(n_, 0.127), keep)
        mine_t = [t for t in RMT if t[6] == n_]; mine_v = [v for v in RMV if v[3] == n_]
        for g in groups[n_]:
            for k, (tx, ty, ls) in enumerate(g):
                if len(ls) != 1: continue
                for step in range(25):
                    l = ls[0]; ci, cj = w.cell(tx, ty)
                    if not boxed(w, l, ci, cj) and not (n_ in KEEPFAN and step == 0): break
                    nxt = None
                    # on a pad, any removed piece that ends inside the pad counts
                    prect = None
                    for c_, l_, p_ in padsof[n_]:
                        if near(c_[0], c_[1], tx, ty): prect = p_
                    def at(x, y):
                        return near(x, y, tx, ty) or (prect is not None and prect[0] - 0.01 <= x <= prect[2] + 0.01 and prect[1] - 0.01 <= y <= prect[3] + 0.01)
                    cands = [t for t in mine_t if LAYERS.index(t[0]) == l and (at(t[1], t[2]) != at(t[3], t[4]) or (at(t[1], t[2]) and abs(math.hypot(t[1] - tx, t[2] - ty) - math.hypot(t[3] - tx, t[4] - ty)) > 0.05))]
                    # more branches leave this spot: give the others back too and walk each one as its own end
                    for t in cands[1:]:
                        fx, fy = (t[3], t[4]) if at(t[1], t[2]) and (not at(t[3], t[4]) or math.hypot(t[3] - tx, t[4] - ty) > math.hypot(t[1] - tx, t[2] - ty)) else (t[1], t[2])
                        mine_t.remove(t); RMT[:] = [q for q in RMT if q is not t]; keepback.append(t); back += 1
                        hv = [v for v in mine_v if math.hypot(v[0] - fx, v[1] - fy) < v[2] / 2 - 0.01]
                        if hv:
                            mine_v.remove(hv[0]); RMV[:] = [q for q in RMV if q is not hv[0]]; keepv.append(hv[0]); g.append((hv[0][0], hv[0][1], [0, 1, 2, 3]))
                        else: g.append((fx, fy, [l]))
                    for t in mine_t:
                        if LAYERS.index(t[0]) != l: continue
                        a_in, b_in = at(t[1], t[2]), at(t[3], t[4])
                        da_, db_ = math.hypot(t[1] - tx, t[2] - ty), math.hypot(t[3] - tx, t[4] - ty)
                        if a_in and (not b_in or db_ > da_ + 0.05): nxt = (t, t[3], t[4])
                        elif b_in and (not a_in or da_ > db_ + 0.05): nxt = (t, t[1], t[2])
                        if nxt: break
                    if not nxt: break
                    t, nx_, ny_ = nxt
                    hv = [v for v in mine_v if math.hypot(v[0] - nx_, v[1] - ny_) < v[2] / 2 - 0.01]
                    if hv:
                        # the piece ends on a via: keep both and start from the via on any layer
                        mine_t.remove(t); RMT[:] = [q for q in RMT if q is not t]; keepback.append(t)
                        mine_v.remove(hv[0]); RMV[:] = [q for q in RMV if q is not hv[0]]; keepv.append(hv[0])
                        tx, ty, ls = hv[0][0], hv[0][1], [0, 1, 2, 3]; back += 2; break
                    if any(p_[0] - 0.01 <= nx_ <= p_[2] + 0.01 and p_[1] - 0.01 <= ny_ <= p_[3] + 0.01 for c_, l_, p_ in padsof[n_]): break
                    mine_t.remove(t); RMT[:] = [q for q in RMT if q is not t]; keepback.append(t); tx, ty = nx_, ny_; back += 1
                g[k] = (tx, ty, ls)
        # a group whose ends met while backing up needs no route
        groups[n_] = [g for g in groups[n_] if not (len(g) == 2 and near(g[0][0], g[0][1], g[1][0], g[1][1]) and set(g[0][2]) & set(g[1][2]))]
    RB = [SPLIT[id(t)][0] if id(t) in SPLIT else t for t in RMT]
    split_add = [['PCB_TRACK', r.nets[o[6]].GetNetname(), r.b.GetLayerID(o[0]), FMm(o[1]), FMm(o[2]), FMm(o[3]), FMm(o[4]), FMm(o[5]), 0] for (orig, o, ins) in SPLIT.values() if any(q is ins for q in RMT)]
    removed = [['PCB_TRACK', r.nets[t[6]].GetNetname(), r.b.GetLayerID(t[0]), FMm(t[1]), FMm(t[2]), FMm(t[3]), FMm(t[4])] for t in RB] + [['PCB_VIA', r.nets[v[3]].GetNetname(), 0, FMm(v[0]), FMm(v[1]), FMm(v[0]), FMm(v[1])] for v in RMV]
    json.dump(removed, open(out + '.removed', 'w'))
    r.tr += keepback; r.vi += keepv
    print('gave back %d pieces at boxed-in cut ends' % back, flush=True)
    # power pours on signal layers, by their real outline: no new track or via inside, they would cut the pour
    pour = {}
    for z in r.b.Zones():
        if z.GetIsRuleArea() or z.GetNetname().startswith('GND') or z.GetZoneName() not in ('P1V0_FEED', 'P1V8_DECAP', 'P1V0_DECAP'): continue
        for l_ in z.GetLayerSet().Seq():
            ln = r.b.GetLayerName(l_)
            if ln not in LAYERS: continue
            bb = z.GetBoundingBox(); o = z.Outline(); nx_ = int(round((math.ceil(x1) - math.floor(x0)) / 0.1)) + 1; ny_ = int(round((math.ceil(y1) - math.floor(y0)) / 0.1)) + 1
            m = pour.setdefault(ln, np.zeros((ny_, nx_), bool))
            for j in range(ny_):
                yy = math.floor(y0) + j * 0.1
                if yy < mm(bb.GetY()) - 0.2 or yy > mm(bb.GetBottom()) + 0.2: continue
                for i in range(nx_):
                    xx = math.floor(x0) + i * 0.1
                    if mm(bb.GetX()) - 0.2 <= xx <= mm(bb.GetRight()) + 0.2 and o.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(xx), pcbnew.FromMM(yy)), -1, pcbnew.FromMM(0.2)): m[j, i] = True
    # inside a pour, new copper may only go where removed copper was: the pour keeps the cuts it already had
    X0, Y0 = math.floor(x0), math.floor(y0); pourv = None; PW = float(os.environ.get('PF_POURW', '1.5'))
    for ln, m in pour.items():
        ok_t = np.zeros(m.shape, bool); ok_v = np.zeros(m.shape, bool)
        for t in RMT:
            if t[0] != ln: continue
            n_s = max(2, int(math.hypot(t[3] - t[1], t[4] - t[2]) / 0.05) + 1)
            ii = np.array([int(round((t[1] + (t[3] - t[1]) * k / n_s - X0) / 0.1)) for k in range(n_s + 1)]); jj = np.array([int(round((t[2] + (t[4] - t[2]) * k / n_s - Y0) / 0.1)) for k in range(n_s + 1)])
            # one more track beside an existing slot only widens that slot
            for a, b in disk(PW):
                x = ii + a; y = jj + b; okk = (x >= 0) & (y >= 0) & (x < m.shape[1]) & (y < m.shape[0]); ok_t[y[okk], x[okk]] = True
            for a, b in disk(max(PW - 1.5, 0)):
                x = ii + a; y = jj + b; okk = (x >= 0) & (y >= 0) & (x < m.shape[1]) & (y < m.shape[0]); ok_v[y[okk], x[okk]] = True
        for v in RMV:
            i_, j_ = int(round((v[0] - X0) / 0.1)), int(round((v[1] - Y0) / 0.1))
            for a, b in disk(3.0):
                if 0 <= i_ + a < m.shape[1] and 0 <= j_ + b < m.shape[0]: ok_t[j_ + b, i_ + a] = True
            for a, b in disk(1.0):
                if 0 <= i_ + a < m.shape[1] and 0 <= j_ + b < m.shape[0]: ok_v[j_ + b, i_ + a] = True
        pour[ln] = m & ~ok_t; pv = m & ~ok_v; pourv = pv if pourv is None else (pourv | pv)
    for n_ in rip:
        w = Win(r, box, {n_}, nc, nc.get(n_, 0.127), keep)
        for ln, m in pour.items():
            w.tm[LAYERS.index(ln)] |= m
        if pourv is not None: w.vm |= pourv
        w.tmc = np.ascontiguousarray(np.stack(w.tm).astype(np.uint8)); w.vmc = np.ascontiguousarray(w.vm.astype(np.uint8)); wins[n_] = w
    w0 = wins[rip[0]]; ny, nx = w0.vm.shape; inb = w0.inb
    print('static maps built, %.0f s, grid %d x %d' % (time.time() - t0, nx, ny), flush=True)
    occT = np.zeros((4, ny, nx), np.int16); occV = np.zeros((ny, nx), np.int16)
    hist = np.zeros((4, ny, nx), np.float32); histV = np.zeros((ny, nx), np.float32)
    def stamp(m, ii, jj, offs):
        for a, b in offs:
            x = ii + a; y = jj + b; ok = (x >= 0) & (y >= 0) & (x < nx) & (y < ny); m[y[ok], x[ok]] = True
    def halo(paths):
        T = np.zeros((4, ny, nx), bool); V = np.zeros((ny, nx), bool)
        for path in paths:
            arr = np.array(path, np.int32); L, I, J = arr[:, 0], arr[:, 1], arr[:, 2]; ib = inb[J, I]
            for l in range(4):
                for k, sel in ((0, (L == l) & ib), (1, (L == l) & ~ib)):
                    if sel.any():
                        stamp(T[l], I[sel], J[sel], D_TT[k]); stamp(V, I[sel], J[sel], D_VT[k])
            for k in range(len(path) - 1):
                if path[k][0] != path[k + 1][0]:
                    i, j = path[k][1], path[k][2]; q = 0 if inb[j, i] else 1; ii = np.array([i]); jj = np.array([j])
                    for l in range(4): stamp(T[l], ii, jj, D_VT[q])
                    stamp(V, ii, jj, D_VV[q])
        return T, V
    for n_ in os.environ.get('PF_DEBUG', '').split(','):
        if n_ in groups: print('groups', n_, groups[n_], flush=True)
    DBG = set(os.environ.get('PF_DEBUG', '').split(','))
    state = {}
    pf = float(os.environ.get('PF_START', '0.6')); dead = set()
    order = sorted(rip, key=lambda n_: (n_ not in was_open, n_))
    zc = np.zeros((4, ny, nx), np.float32); zv = np.zeros((ny, nx), np.float32)
    def route_net(n_, pfac, hardmode=False):
        w = wins[n_]
        if n_ in state:
            _, T, V = state.pop(n_); occT[:] -= T; occV[:] -= V
        if hardmode:
            cost, vcost = zc, zv; tmc = np.ascontiguousarray(w.tmc | (occT > 0)); vmc = np.ascontiguousarray(w.vmc | (occV > 0))
        else:
            cost = np.ascontiguousarray((occT * pfac + hist).astype(np.float32)); vcost = np.ascontiguousarray((occV * (pfac * 4.0) + histV).astype(np.float32)); tmc, vmc = w.tmc, w.vmc
        paths = []
        for g in groups[n_]:
            left = list(g[1:]); t0_ = g[0]; c0 = w.cell(t0_[0], t0_[1]); tree = [(l, c0[0], c0[1]) for l in t0_[2]]; exact = {(l, c0[0], c0[1]): (t0_[0], t0_[1]) for l in t0_[2]}
            while left:
                left.sort(key=lambda t_: min(abs(t_[0] - w.pt(c[1], c[2])[0]) + abs(t_[1] - w.pt(c[1], c[2])[1]) for c in tree[::7] + tree[-1:]))
                tb = left.pop(0); cb = w.cell(tb[0], tb[1])
                path = c_astar(tmc, vmc, cost, vcost, tree, cb[0], cb[1], tb[2], VIA_COST, 1.5, 6000000)
                if path is None:
                    if n_ in DBG: print('   leg failed', n_, 'to', tb, 'from tree of', len(tree), 'goal blocked', [bool(tmc[l, cb[1], cb[0]]) for l in tb[2]], 'src blocked', [bool(tmc[c[0], c[2], c[1]]) for c in tree[:4]], flush=True)
                    return False
                paths.append((path, exact.get(path[0]), (tb[0], tb[1])))
                tree += path + [(l, cb[0], cb[1]) for l in tb[2]]
                for l in tb[2]: exact[(l, cb[0], cb[1])] = (tb[0], tb[1])
        T, V = halo([p[0] for p in paths]); occT[:] += T; occV[:] += V; state[n_] = (paths, T, V)
        return True
    def conflicts(n_):
        paths, T, V = state[n_]; c = 0
        for path, _, _ in paths:
            arr = np.array(path, np.int32); L, I, J = arr[:, 0], arr[:, 1], arr[:, 2]
            c += int(((occT[L, J, I] - T[L, J, I]) > 0).sum())
            for k in range(len(path) - 1):
                if path[k][0] != path[k + 1][0] and occV[path[k][2], path[k][1]] - V[path[k][2], path[k][1]] > 0: c += 5
        return c
    INIT = os.environ.get('PF_INIT')
    if INIT:
        for n_, ps in json.load(open(INIT)).items():
            if n_ in groups:
                ps = [([tuple(c) for c in p[0]], tuple(p[1]) if p[1] else None, tuple(p[2])) for p in ps]
                T, V = halo([p[0] for p in ps]); occT[:] += T; occV[:] += V; state[n_] = (ps, T, V)
        pf = 8.0
    if os.environ.get('PF_DIAG'):
        for f in [n_ for n_ in rip if n_ not in state]:
            if not route_net(f, 6.0): print('diag', f, 'no path'); continue
            paths = state[f][0]
            for n_, (ps, Tn, Vn) in list(state.items()):
                if n_ == f: continue
                hit = [(LAYERS[c[0]], wins[f].pt(c[1], c[2])) for p in paths for c in p[0] if Tn[c[0], c[2], c[1]]]
                if hit: print('diag', f, 'overlaps', n_, len(hit), 'cells, first', hit[0], 'last', hit[-1])
            print('diag', f, 'path corners', [(LAYERS[c[0]], wins[f].pt(c[1], c[2])) for p in paths for c in p[0][::25]])
            _, T, V = state.pop(f); occT[:] -= T; occV[:] -= V
        return
    # nets that were routed but cannot be routed here even alone are put back as they were: run again with them locked
    if not INIT and not os.environ.get('PF_DIAG'):
        stuck = []
        for n_ in rip:
            if route_net(n_, 0.0):
                _, T, V = state.pop(n_); occT[:] -= T; occV[:] -= V
            elif n_ not in was_open: stuck.append(n_)
        if stuck:
            print('locking nets that cannot be re-routed alone:', stuck, flush=True)
            env = dict(os.environ); env['PF_LOCK'] = ','.join(sorted(LOCK | set(stuck)))
            sys.stdout.flush(); os.execve(sys.executable, [sys.executable] + sys.argv, env)
    best = None; rng = __import__('random').Random(int(os.environ.get('PF_SEED', '1'))); HINC = float(os.environ.get('PF_HINC', '1.0'))
    for it in range(ITERS):
        t1 = time.time()
        for n_ in order:
            if n_ in dead: continue
            if (it or INIT) and n_ in state and not conflicts(n_): continue
            if not route_net(n_, pf):
                dead.add(n_); print('   no path even through others:', n_, groups[n_], flush=True)
        cf = {n_: conflicts(n_) for n_ in state}; bad = {n_: c for n_, c in cf.items() if c}
        print('round %d: price %.1f, %d nets routed, %d in conflict, %.0f s' % (it, pf, len(state), len(bad), time.time() - t1), ' '.join(sorted(bad))[:150], flush=True)
        if best is None or len(bad) < best[0]:
            best = (len(bad), {n_: state[n_][0] for n_ in state}, dict(bad))
        if not bad: break
        over = occT >= 2; hist += over * np.float32(HINC); histV += (occV >= 2) * np.float32(HINC * 3)
        pf = min(pf * 1.25, 50.0)
        rng.shuffle(order)
    nbad, paths_of, bad = best
    dropped = []
    # rebuild the best round, take out every net that overlaps another, then put those back one at a time with
    # hard blocking, trying many orders and keeping the order that loses the fewest
    occT[:] = 0; occV[:] = 0; state.clear()
    for n_, ps in paths_of.items():
        T, V = halo([p[0] for p in ps]); occT[:] += T; occV[:] += V; state[n_] = (ps, T, V)
    C = sorted(n_ for n_ in list(state) if conflicts(n_)) + sorted(n_ for n_ in rip if n_ not in state)
    for n_ in C:
        if n_ in state:
            _, T, V = state.pop(n_); occT[:] -= T; occV[:] -= V
    base = dict(state); bo = (occT.copy(), occV.copy()); bestt = None
    TRIALS = int(os.environ.get('PF_TRIALS', '400')); t2 = time.time()
    for trial in range(TRIALS if C else 0):
        state.clear(); state.update(base); occT[:] = bo[0]; occV[:] = bo[1]
        o = list(C)
        if trial == 0: o.sort(key=lambda n_: (n_ in was_open, n_))
        else:
            rng.shuffle(o)
            if trial % 2: o.sort(key=lambda n_: n_ in was_open)
        failed = [n_ for n_ in o if not route_net(n_, 0, True)]
        score = (len([n_ for n_ in failed if n_ not in was_open]), len(failed))
        if bestt is None or score < bestt[0]:
            bestt = (score, {n_: state[n_][0] for n_ in state}, failed); print('   order trial %d: %d nets back in, lost %s' % (trial, len(o) - len(failed), failed), flush=True)
        if score == (0, 0): break
    if bestt:
        state.clear(); occT[:] = 0; occV[:] = 0
        for n_, ps in bestt[1].items():
            T, V = halo([p[0] for p in ps]); occT[:] += T; occV[:] += V; state[n_] = (ps, T, V)
        dropped = list(bestt[2])
    json.dump({n_: [[p[0], p[1], p[2]] for p in state[n_][0]] for n_ in state}, open(out + '.state', 'w'))
    # repair: put a lost net in through the others, pull the nets it overlaps, seat it, then seat the pulled ones
    # again (each may pull others in turn). a move is kept only when everything pulled is back
    def blockers(f):
        paths, T, V = state[f]; out_ = []
        cells = np.zeros((4, ny, nx), bool); vc = np.zeros((ny, nx), bool)
        for path, _, _ in paths:
            arr = np.array(path, np.int32); cells[arr[:, 0], arr[:, 2], arr[:, 1]] = True
            for k in range(len(path) - 1):
                if path[k][0] != path[k + 1][0]: vc[path[k][2], path[k][1]] = True
        for n_, (ps, Tn, Vn) in state.items():
            if n_ != f and ((Tn & cells).any() or (Vn & vc).any()): out_.append(n_)
        return out_
    def place(f, depth, banned, budget):
        if route_net(f, 0, True): return True
        if depth <= 0 or budget[0] <= 0: return False
        budget[0] -= 1
        global_noise = rng.random()
        # soft route with a little noise so that repeated attempts pick different victims
        nz = np.ascontiguousarray((np.random.default_rng(rng.randrange(1 << 30)).random((4, ny, nx)) * 0.6).astype(np.float32))
        w = wins[f]; hist_save = hist.copy(); hist[:] = nz
        for b_ in banned:
            if b_ in state: hist[:] += state[b_][1] * np.float32(1000.0)
        ok = route_net(f, 6.0); hist[:] = hist_save
        if not ok: return False
        B = blockers(f)
        if not B or len(B) > int(os.environ.get('PF_MAXB', '4')) or any(b_ in banned for b_ in B):
            _, T, V = state.pop(f); occT[:] -= T; occV[:] -= V; return False
        _, T, V = state.pop(f); occT[:] -= T; occV[:] -= V
        saved = {}
        for b_ in B:
            saved[b_] = state.pop(b_); occT[:] -= saved[b_][1]; occV[:] -= saved[b_][2]
        if not route_net(f, 0, True):
            for b_ in B: state[b_] = saved[b_]; occT[:] += saved[b_][1]; occV[:] += saved[b_][2]
            return False
        rng.shuffle(B); done_ = []
        for b_ in B:
            if place(b_, depth - 1, banned | {f} | set(done_), budget): done_.append(b_)
            else: break
        if len(done_) == len(B): return True
        # undo: take out what was placed in this call (nested calls restored their own), put the old routes back
        for n_ in [f] + done_:
            if n_ in state:
                _, T, V = state.pop(n_); occT[:] -= T; occV[:] -= V
        return False
    t3 = time.time(); ATT = int(os.environ.get('PF_REPAIR', '300')); DEP = int(os.environ.get('PF_DEPTH', '3'))
    for att in range(ATT):
        if not dropped: break
        f = sorted(dropped, key=lambda n_: (n_ in was_open, rng.random()))[0] if att % 3 else rng.choice(dropped)
        snap = (dict(state), occT.copy(), occV.copy())
        if place(f, DEP, frozenset(), [40]) and all(n_ in state for n_ in snap[0]):
            dropped.remove(f); print('   repair %d: %s is in, still out: %s' % (att, f, dropped), flush=True)
        else:
            state.clear(); state.update(snap[0]); occT[:] = snap[1]; occV[:] = snap[2]
    print('repair: %.0f s, out: %s' % (time.time() - t3, dropped), flush=True)
    json.dump({n_: [[p[0], p[1], p[2]] for p in state[n_][0]] for n_ in state}, open(out + '.final', 'w'))
    print('order search: %d nets were in conflict, %.0f s' % (len(C), time.time() - t2), flush=True)
    res = {}
    for n_, (paths, T, V) in state.items():
        items = []; w = wins[n_]
        for path, sa, sb in paths:
            a_xy = sa if sa else w.pt(path[0][1], path[0][2])
            emit(w, path, a_xy, sb, (n_, full_of.get(n_, n_)), lid, items)
        res[n_] = items
    lost = [n_ for n_ in rip if n_ not in res]
    res['__split__'] = split_add
    gained = [n_ for n_ in res if n_ in was_open]
    json.dump(res, open(out, 'w')); json.dump({'rip': rip, 'lost': lost, 'gained': gained, 'dropped': dropped, 'dead': sorted(dead), 'open': sorted(was_open)}, open(out + '.info', 'w'))
    print('result: %d nets routed, newly closed %s, lost %s, never routable %s' % (len(res), gained, lost, sorted(dead)))

if __name__ == '__main__':
    main()
