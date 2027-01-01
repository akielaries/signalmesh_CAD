import collections
import json
import math
import os
import re
import sys

import numpy as np
import pcbnew

# nest.py <in> <out> <layer> <xl> <xr> <y0> <y1> <bans.json> <changes.json>
# re-lay every signal lane that crosses the window from x=xl to x=xr on one layer as horizontal - 45 - horizontal,
# with the bends of neighbouring lanes nested on one corner line (a lane further along the turn bends 0.414 x pitch
# earlier, so the spacing in the diagonal equals the spacing before it). ends outside the window are not moved.
# a lane that cannot be placed clear of vias, pads and the other lanes keeps its present copper.
# env NEST_ESC: xa,xb escape-area lines (width NEST_EW, clearance NEST_ECLR outside them), NEST_W, NEST_CLR,
# NEST_SKIP: comma list of nets, NEST_KEEP: dumpk rows that must stay, NEST_A: fix the corner line position
SRC, DST, LY = sys.argv[1:4]
XL, XR, Y0, Y1 = [float(v) for v in sys.argv[4:8]]
bans = json.load(open(sys.argv[8])) if os.path.exists(sys.argv[8]) else []
CH = sys.argv[9]
W = float(os.environ.get('NEST_W', '0.127'))
CLR = float(os.environ.get('NEST_CLR', '0.1375'))
EW = float(os.environ.get('NEST_EW', '0.1'))
ECLR = float(os.environ.get('NEST_ECLR', '0.0905'))
ESC = [float(v) for v in os.environ['NEST_ESC'].split(',')] if os.environ.get('NEST_ESC') else [-1e9, 1e9]
SKIP = set(os.environ.get('NEST_SKIP', '').split(','))
K = math.tan(math.radians(22.5))
MM = 1e6
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
b = pcbnew.LoadBoard(SRC)
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+'), ('H', 'L'), ('L', 'H')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


KEEP = []
if os.environ.get('NEST_KEEP'):
    for k in json.load(open(os.environ['NEST_KEEP'])):
        if k[0] == 'PCB_TRACK' and b.GetLayerName(k[2]) == LY:
            KEEP.append(((k[3] + k[5]) / 2 / MM, (k[4] + k[6]) / 2 / MM))
# everything is read once, before any removal
SEG = []      # net, ax, ay, bx, by, half width, object, int start, int end, netinfo
VIA = []
other = collections.Counter()
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        VIA.append((n, t.GetPosition().x / MM, t.GetPosition().y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, (t.GetPosition().x, t.GetPosition().y)))
    elif t.GetClass() == 'PCB_TRACK':
        s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)
        if t.GetLayerName() == LY:
            SEG.append([n, s[0] / MM, s[1] / MM, e[0] / MM, e[1] / MM, t.GetWidth() / MM / 2, t, s, e, t.GetNet()])
        else:
            other[(n, s)] += 1
            other[(n, e)] += 1
L = b.GetLayerID(LY)
PADS = []
padpts = collections.defaultdict(set)
for f in b.GetFootprints():
    for p in f.Pads():
        c = p.GetPosition()
        padpts[sh(p.GetNetname())].add((c.x, c.y))
        if p.IsOnLayer(L):
            bb = p.GetBoundingBox()
            PADS.append((sh(p.GetNetname()), bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
viapts = collections.defaultdict(set)
for v in VIA:
    viapts[v[0]].add(v[4])
# chains: unbranched runs of one net on this layer
bynet = collections.defaultdict(list)
for s in SEG:
    bynet[s[0]].append(s)
lanes = []
taken = set()
for n, mine in bynet.items():
    if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or n in SKIP:
        continue
    ends = collections.defaultdict(list)
    for s in mine:
        ends[s[7]].append(s)
        ends[s[8]].append(s)
    fixed = lambda k: len(ends[k]) != 2 or k in viapts[n] or k in padpts[n] or other[(n, k)] > 0
    used = set()
    for s0 in mine:
        if id(s0) in used:
            continue
        chain = [s0]
        pts = [s0[7], s0[8]]
        for side in (0, 1):
            while True:
                k = pts[0] if side == 0 else pts[-1]
                cur = chain[0] if side == 0 else chain[-1]
                if fixed(k):
                    break
                nx = [u for u in ends[k] if u is not cur][0]
                if nx in chain:
                    break
                o = nx[8] if nx[7] == k else nx[7]
                if side == 0:
                    chain.insert(0, nx)
                    pts.insert(0, o)
                else:
                    chain.append(nx)
                    pts.append(o)
        for s in chain:
            used.add(id(s))
        if pts[0][0] > pts[-1][0]:
            pts = pts[::-1]
            chain = chain[::-1]
        fp = [(x / MM, y / MM) for x, y in pts]
        if os.environ.get('NEST_DEBUG') and fp[0][0] < XR and fp[-1][0] > XL:
            print('DBG', n, [(round(x, 2), round(y, 2)) for x, y in fp][:14])
        ia = [i for i, (x, y) in enumerate(fp) if x <= XL + 1e-6]
        if not ia:
            continue
        a = ia[-1]
        iz = [i for i in range(a + 1, len(fp)) if fp[i][0] >= XR - 1e-6]
        if not iz:
            continue
        z = iz[0]
        sp = fp[a:z + 1]
        if any(not (Y0 <= y <= Y1) for x, y in sp) or any(sp[i + 1][0] < sp[i][0] - 1e-6 for i in range(len(sp) - 1)):
            continue
        sub = chain[a:z]
        if any(math.hypot(x - bx, y - by) < 0.8 for x, y in sp for bx, by in bans):
            continue
        if any(math.hypot((u[1] + u[3]) / 2 - kx, (u[2] + u[4]) / 2 - ky) < 0.05 for u in sub for kx, ky in KEEP):
            continue
        p, q = sp[0], sp[-1]
        d = q[1] - p[1]
        lo, hi = max(p[0], XL), min(q[0], XR) - abs(d)
        if hi < lo - 1e-6:
            continue
        # y where the lane crosses the left line, for the order
        yl = p[1]
        for i in range(len(sp) - 1):
            if sp[i][0] <= XL <= sp[i + 1][0] and sp[i + 1][0] > sp[i][0]:
                yl = sp[i][1] + (sp[i + 1][1] - sp[i][1]) * (XL - sp[i][0]) / (sp[i + 1][0] - sp[i][0])
        bends = sum(1 for i in range(1, len(sp) - 1) if abs((sp[i][0] - sp[i - 1][0]) * (sp[i + 1][1] - sp[i][1]) - (sp[i][1] - sp[i - 1][1]) * (sp[i + 1][0] - sp[i][0])) > 1e-9)
        lanes.append(dict(net=n, p=p, q=q, d=d, lo=lo, hi=max(lo, hi), sub=sub, sp=sp, ip=pts[a], iq=pts[z], yl=yl, netinfo=sub[0][9], bends=bends))
        for u in sub:
            taken.add(id(u))
lanes.sort(key=lambda l: l['yl'])
# static obstacles on this layer: every track that is not part of a lane, vias, pads
oa, ob, oh, on = [], [], [], []
for s in SEG:
    if id(s) not in taken:
        oa.append((s[1], s[2])); ob.append((s[3], s[4])); oh.append(s[5]); on.append(s[0])
for v in VIA:
    oa.append((v[1], v[2])); ob.append((v[1], v[2])); oh.append(v[3]); on.append(v[0])
for n, l, t, r, bt in PADS:
    if r < XL - 6 or l > XR + 6 or bt < Y0 - 2 or t > Y1 + 2:
        continue
    for a, c in (((l, t), (r, t)), ((r, t), (r, bt)), ((r, bt), (l, bt)), ((l, bt), (l, t))):
        oa.append(a); ob.append(c); oh.append(0.0); on.append(n)
    if r - l >= bt - t:
        h = (bt - t) / 2
        oa.append((l + h, (t + bt) / 2)); ob.append((r - h, (t + bt) / 2)); oh.append(h); on.append(n)
    else:
        h = (r - l) / 2
        oa.append(((l + r) / 2, t + h)); ob.append(((l + r) / 2, bt - h)); oh.append(h); on.append(n)
OA, OB, OH = np.array(oa), np.array(ob), np.array(oh)
ON = np.array(on)


def d_ps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = np.where(d2 > 0, ((px - ax) * dx + (py - ay) * dy) / np.where(d2 > 0, d2, 1), 0)
    t = np.clip(t, 0, 1)
    return np.hypot(px - ax - t * dx, py - ay - t * dy)


def segdist(p1, p2, A, B):
    d = np.minimum(np.minimum(d_ps(p1[0], p1[1], A[:, 0], A[:, 1], B[:, 0], B[:, 1]), d_ps(p2[0], p2[1], A[:, 0], A[:, 1], B[:, 0], B[:, 1])),
                   np.minimum(d_ps(A[:, 0], A[:, 1], p1[0], p1[1], p2[0], p2[1]), d_ps(B[:, 0], B[:, 1], p1[0], p1[1], p2[0], p2[1])))
    o = lambda ax, ay, bx, by, cx, cy: (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    o1 = o(p1[0], p1[1], p2[0], p2[1], A[:, 0], A[:, 1]); o2 = o(p1[0], p1[1], p2[0], p2[1], B[:, 0], B[:, 1])
    o3 = o(A[:, 0], A[:, 1], B[:, 0], B[:, 1], p1[0], p1[1]); o4 = o(A[:, 0], A[:, 1], B[:, 0], B[:, 1], p2[0], p2[1])
    return np.where((o1 * o2 < 0) & (o3 * o4 < 0), 0.0, d)


def pieces(pts):
    # split at the escape lines; each piece carries its width and clearance
    out = []
    for a, c in zip(pts, pts[1:]):
        if math.hypot(c[0] - a[0], c[1] - a[1]) < 1e-9:
            continue
        cut = [a]
        for xl in ESC:
            if a[0] < xl - 1e-9 and c[0] > xl + 1e-9:
                cut.append((xl, a[1] + (c[1] - a[1]) * (xl - a[0]) / (c[0] - a[0])))
        cut.append(c)
        for u, v in zip(cut, cut[1:]):
            mid = (u[0] + v[0]) / 2
            inner = ESC[0] <= mid <= ESC[1]
            out.append((u, v, (W if inner else EW) / 2, CLR if inner else ECLR))
    return out


def shape(l, xa):
    p, q, d = l['p'], l['q'], l['d']
    pts = [p, (xa, p[1]), (xa + abs(d), q[1]), q]
    return [pts[i] for i in range(len(pts)) if i == 0 or math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) > 1e-9]


def hits_static(l, pcs):
    for u, v, hw, clr in pcs:
        d = segdist(u, v, OA, OB) - OH - hw
        bad = (d < clr) & (ON != l['net'])
        # own copper: only crossing something that is not at the two ends matters, and vias of the net are fine
        if bad.any():
            return True
    return False


def hits_lane(pcs, other_pcs):
    A = np.array([o[0] for o in other_pcs]); B = np.array([o[1] for o in other_pcs]); H = np.array([o[2] for o in other_pcs])
    for u, v, hw, clr in pcs:
        if ((segdist(u, v, A, B) - H - hw) < clr).any():
            return True
    return False


def old_pcs(l):
    return [((u[1], u[2]), (u[3], u[4]), u[5], 0.0) for u in l['sub']]


def solve(A):
    yref = (Y0 + Y1) / 2
    state = []
    for l in lanes:
        if abs(l['d']) < 1e-9:
            ideal = l['lo']
        elif l['d'] > 0:
            ideal = A - K * (l['yl'] - yref)
        else:
            ideal = A + K * (l['yl'] - yref) - abs(l['d'])
        xa = min(max(ideal, l['lo']), l['hi'])
        xa = round(xa / 0.025) * 0.025
        xa = min(max(xa, l['lo']), l['hi'])
        state.append(dict(ideal=ideal, xa=xa, new=True))
    cur = lambda i: pieces(shape(lanes[i], state[i]['xa'])) if state[i]['new'] else old_pcs(lanes[i])

    def ok(i, pcs):
        if hits_static(lanes[i], pcs):
            return False
        for j in range(len(lanes)):
            if j != i and abs(lanes[j]['yl'] - lanes[i]['yl']) < 12 and hits_lane(pcs, cur(j)):
                return False
        return True

    for rnd in range(6):
        changed = False
        for i, l in enumerate(lanes):
            if not state[i]['new']:
                continue
            if ok(i, cur(i)):
                continue
            changed = True
            cand = sorted(np.arange(l['lo'], l['hi'] + 1e-9, 0.05), key=lambda x: abs(x - state[i]['ideal']))
            for xa in cand[:160]:
                if ok(i, pieces(shape(l, float(xa)))):
                    state[i]['xa'] = float(xa)
                    break
            else:
                state[i]['new'] = False
        if not changed:
            break
    else:
        for i in range(len(lanes)):
            if state[i]['new'] and not ok(i, cur(i)):
                state[i]['new'] = False
    placed = sum(1 for s in state if s['new'])
    off = sum(abs(s['xa'] - s['ideal']) for s in state if s['new'])
    return placed, off, state


if os.environ.get('NEST_A'):
    cands = [float(os.environ['NEST_A'])]
else:
    cands = list(np.arange(XL + 0.5, XR - 0.5 + 1e-9, 0.5))
best = None
for A in cands:
    placed, off, state = solve(float(A))
    if best is None or (placed, -off) > (best[0], -best[1]):
        best = (placed, off, state, float(A))
placed, off, state, A = best
changes = []
for l, s in zip(lanes, state):
    if not s['new']:
        continue
    pts = shape(l, s['xa'])
    nb = len(pts) - 2
    if len(pts) == len(l['sp']) and all(math.hypot(a[0] - c[0], a[1] - c[1]) < 1e-6 for a, c in zip(pts, l['sp'])):
        continue
    for u in l['sub']:
        b.Remove(u[6])
    pcs = pieces(pts)
    for k, (u, v, hw, clr) in enumerate(pcs):
        iu = l['ip'] if k == 0 else (int(round(u[0] * MM)), int(round(u[1] * MM)))
        iv = l['iq'] if k == len(pcs) - 1 else (int(round(v[0] * MM)), int(round(v[1] * MM)))
        if iu == iv:
            continue
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(*iu))
        t.SetEnd(pcbnew.VECTOR2I(*iv))
        t.SetWidth(int(round(hw * 2 * MM)))
        t.SetLayer(L)
        t.SetNet(l['netinfo'])
        b.Add(t)
    changes.append([l['net'], LY, l['bends'], nb, l['sp'], pts])
pcbnew.SaveBoard(DST, b)
json.dump(changes, open(CH, 'w'))
print('NEST', LY, 'lanes', len(lanes), 'placed', placed, 'changed', len(changes), 'corner line', A, 'bends', sum(c[2] for c in changes), '->', sum(c[3] for c in changes),
      'kept', [l['net'] for l, s in zip(lanes, state) if not s['new']])
