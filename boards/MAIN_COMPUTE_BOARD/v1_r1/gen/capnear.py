import collections
import json
import math
import re
import sys
import pcbnew
# move decoupling capacitors next to the part they belong to
#   plan:  capnear.py plan <board> <targets.json> <plan.json>
#          for each cap the nearest legal spot to a rail pin of its part, either side: courtyard clear, pads
#          clear of other nets, and each pad either lands on same-net copper (a via, a track) or takes a via
#          in the pad down to a plane of its net. caps that cannot get clearly closer stay where they are
#   apply: capnear.py apply <board> <plan.json> [ref to skip ...]
#          moves the parts, adds the vias, removes the stub copper left at the old pads
MM = 1e6
import os
CLR = float(os.environ.get("CAP_CLR", "0.13"))
VR, VD = 0.225, 0.2          # via in pad: 0.45 / 0.2
mode, PCB = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(PCB)
mm = pcbnew.ToMM
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
CU = list(b.GetEnabledLayers().CuStack())
OUT = {False: pcbnew.F_Cu, True: pcbnew.B_Cu}


def pad_local(f):
    # two-pad part: half pitch and pad size in the part's own frame, courtyard size likewise
    p = list(f.Pads())
    hp = math.hypot(p[0].GetPosition().x - p[1].GetPosition().x, p[0].GetPosition().y - p[1].GetPosition().y) / 2 / MM
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd).BBox()
    cw, ch = mm(c.GetWidth()), mm(c.GetHeight())
    if round(f.GetOrientationDegrees()) % 180 == 90:
        cw, ch = ch, cw
    return hp, mm(p[0].GetSize().x), mm(p[0].GetSize().y), cw, ch


if mode == 'apply':
    plan = json.load(open(sys.argv[3]))
    skip = set(sys.argv[4:])
    kill = set()
    for ref, m in plan.items():
        if ref not in skip:
            kill |= set(m['kill'])
    dead = [t for t in b.Tracks() if t.m_Uuid.AsString() in kill]
    for t in dead:
        b.Remove(t)
    n = 0
    for ref, m in plan.items():
        if ref in skip:
            continue
        f = b.FindFootprintByReference(ref)
        if f.IsFlipped() != m['back']:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetPosition(V(m['x'], m['y']))
        want = m['pads']
        for rot in (m['rot'], m['rot'] + 180):
            f.SetOrientationDegrees(rot)
            if all(abs(mm(p.GetPosition().x) - want[p.GetNumber()][0]) < 0.01 and abs(mm(p.GetPosition().y) - want[p.GetNumber()][1]) < 0.01 for p in f.Pads()):
                break
        else:
            raise SystemExit('pad mismatch ' + ref)
        for net, x, y in m['vias']:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(x, y)); v.SetWidth(pcbnew.F_Cu, int(2 * VR * MM)); v.SetDrill(int(VD * MM))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(b.FindNet(net))
            b.Add(v)
        for net, layer, x0, y0, x1, y1, w in m['bridges']:
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetWidth(int(w * MM)); t.SetLayer(layer); t.SetNet(b.FindNet(net))
            b.Add(t)
        n += 1
    b.Save(PCB)
    print('moved', n, 'removed', len(dead))
    sys.exit()

targets = json.load(open(sys.argv[3]))      # cap ref -> part ref
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
CELL = 1.0
segs = collections.defaultdict(lambda: collections.defaultdict(list))   # layer -> cell -> seg
vias = collections.defaultdict(list)
padsl = collections.defaultdict(lambda: collections.defaultdict(list))  # outer layer -> cell -> rect
court = collections.defaultdict(lambda: collections.defaultdict(list))  # back? -> cell -> rect


def cells(x0, y0, x1, y1):
    for cx in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
        for cy in range(int(math.floor(y0 / CELL)), int(math.floor(y1 / CELL)) + 1):
            yield cx, cy


def put(store, x0, y0, x1, y1, item):
    for c in cells(min(x0, x1) - 0.5, min(y0, y1) - 0.5, max(x0, x1) + 0.5, max(y0, y1) + 0.5):
        store[c].append(item)


def near(store, x0, y0, x1, y1):
    seen = set()
    for c in cells(x0, y0, x1, y1):
        for it in store.get(c, ()):
            if id(it) not in seen:
                seen.add(id(it))
                yield it


TR = []
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        it = (mm(p.x), mm(p.y), mm(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetname(), t.m_Uuid.AsString())
        put(vias, it[0], it[1], it[0], it[1], it)
    else:
        it = (mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()) / 2, t.GetNetname(), t.m_Uuid.AsString(), t.GetLayer())
        put(segs[t.GetLayer()], it[0], it[1], it[2], it[3], it)
        TR.append(it)
fps = {f.GetReference(): f for f in b.GetFootprints()}
for ref, f in fps.items():
    tht = any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in f.Pads())
    for back in ((False, True) if tht else (f.IsFlipped(),)):
        c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
        it = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()), ref)
        put(court[back], it[0], it[1], it[2], it[3], it)
    for p in f.Pads():
        bb = p.GetBoundingBox()
        it = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()), p.GetNetname(), ref)
        for ly in (pcbnew.F_Cu, pcbnew.B_Cu):
            if p.IsOnLayer(ly):
                put(padsl[ly], it[0], it[1], it[2], it[3], it)
planes = collections.defaultdict(list)       # net -> (zone, layer)
outer_zones = collections.defaultdict(list)  # outer layer -> zones of other nets to stay out of
for z in b.Zones():
    if z.GetIsRuleArea():
        bb = z.GetBoundingBox()
        it = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()), 'RULE')
        for back in (False, True):
            put(court[back], it[0], it[1], it[2], it[3], it)
        continue
    for ly in z.GetLayerSet().CuStack():
        planes[z.GetNetname()].append((z, ly))
        if ly in (pcbnew.F_Cu, pcbnew.B_Cu) and z.GetNetname() != 'GND':
            outer_zones[ly].append(z)
e = b.GetBoardEdgesBoundingBox()
EX0, EY0, EX1, EY1 = mm(e.GetLeft()) + 1, mm(e.GetTop()) + 1, mm(e.GetRight()) - 1, mm(e.GetBottom()) - 1


def d_rect_pt(r, x, y):
    return math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3]))


def d_pt_seg(x, y, s):
    dx, dy = s[2] - s[0], s[3] - s[1]
    L2 = dx * dx + dy * dy
    k = 0 if L2 == 0 else max(0, min(1, ((x - s[0]) * dx + (y - s[1]) * dy) / L2))
    return math.hypot(x - s[0] - k * dx, y - s[1] - k * dy)


def d_rect_seg(r, s):
    n = max(1, int(math.hypot(s[2] - s[0], s[3] - s[1]) / 0.05))
    return min(d_rect_pt(r, s[0] + (s[2] - s[0]) * k / n, s[1] + (s[3] - s[1]) * k / n) for k in range(n + 1))


def pad_check(r, ly, net, own):
    # None if the pad collides with another net, else True when it already touches same-net copper
    conn = False
    for s in near(segs[ly], r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1):
        if s[6] in own or s[6] in killed:
            continue
        d = d_rect_seg(r, s)
        if s[5] != net:
            if d < s[4] + CLR:
                return None
        elif d == 0:
            conn = s[6]
    for v in near(vias, r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1):
        if v[4] in own or v[4] in killed:
            continue
        d = d_rect_pt(r, v[0], v[1])
        if v[3] != net:
            if d < v[2] + CLR:
                return None
        elif d == 0:
            conn = v[4]
        elif d < v[2] + 0.02:
            return None     # half on a same-net via: not a clean joint
    for p in near(padsl[ly], r[0] - 1, r[1] - 1, r[2] + 1, r[3] + 1):
        if p[5] in own:
            continue
        gap = max(p[0] - r[2], r[0] - p[2], p[1] - r[3], r[1] - p[3])
        if gap < (CLR if p[4] != net else 0.1):
            return None
    for z in outer_zones[ly]:
        if z.GetNetname() != net and z.HitTestFilledArea(ly, V((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)):
            return None
    return conn


def via_ok(x, y, net, own):
    for ly in CU:
        for s in near(segs[ly], x - 1, y - 1, x + 1, y + 1):
            if s[5] != net and s[6] not in own and d_pt_seg(x, y, s) < VR + s[4] + CLR:
                return False
    for v in near(vias, x - 1.5, y - 1.5, x + 1.5, y + 1.5):
        if v[4] not in own and math.hypot(v[0] - x, v[1] - y) < VR + v[2] + 0.22 + (CLR - 0.13):
            return False
    for ly in (pcbnew.F_Cu, pcbnew.B_Cu):
        for p in near(padsl[ly], x - 1, y - 1, x + 1, y + 1):
            if p[4] != net and p[5] not in own and d_rect_pt(p, x, y) < VR + CLR:
                return False
    for n2, zl in planes.items():
        pass
    return True


def plane_at(net, x, y):
    return any(z.HitTestFilledArea(ly, V(x, y)) for z, ly in planes.get(net, ()))


def big(v):
    return bool(re.match(r'^(10|22|47|100|330)uF', v))


rail_of = lambda f: ([p.GetNetname() for p in f.Pads() if p.GetNetname() != 'GND'] or ['GND'])[0]
# how many caps already sit at each pin of each part
crowd = collections.Counter()
plan = {}
killed, used = set(), set()
order = sorted(targets, key=lambda r: (rail_of(fps[r]) in planes, big(fps[r].GetValue()), int(re.sub(r'\D', '', r))))
for ref in order:
    f, tgt = fps[ref], fps[targets[ref]]
    rail = rail_of(f)
    pins = [(mm(p.GetPosition().x), mm(p.GetPosition().y), p.GetNumber()) for p in tgt.Pads() if p.GetNetname() == rail]
    if not pins:
        print(ref, 'no rail pin on', targets[ref]); continue
    cx, cy = mm(f.GetPosition().x), mm(f.GetPosition().y)
    old = min(math.hypot(px - cx, py - cy) for px, py, _ in pins)
    limit = max(2.0, 0.6 * old) if not big(f.GetValue()) else max(6.0, 0.5 * old)
    hp, pw, ph, cw, ch = pad_local(f)
    own = {ref}
    stubs = []
    # copper that only serves this cap at its present place
    oldpads = [(mm(p.GetBoundingBox().GetLeft()), mm(p.GetBoundingBox().GetTop()), mm(p.GetBoundingBox().GetRight()), mm(p.GetBoundingBox().GetBottom()), p.GetNetname()) for p in f.Pads()]
    oly = OUT[f.IsFlipped()]
    bridges = []
    for r in oldpads:
        ends = [(s, (s[0], s[1]) if d_rect_pt(r, s[0], s[1]) == 0 else (s[2], s[3])) for s in near(segs[oly], r[0], r[1], r[2], r[3])
                if s[5] == r[4] and (d_rect_pt(r, s[0], s[1]) == 0 or d_rect_pt(r, s[2], s[3]) == 0)]
        inpad = [v for v in near(vias, r[0], r[1], r[2], r[3]) if v[3] == r[4] and d_rect_pt(r, v[0], v[1]) == 0]
        if len(ends) + len(inpad) >= 2:
            # the pad joined several pieces: keep them and tie their ends together
            pts = [q for _, q in ends] + [(v[0], v[1]) for v in inpad]
            for a, z in zip(pts, pts[1:]):
                if math.hypot(a[0] - z[0], a[1] - z[1]) > 0.15:
                    bridges.append((r[4], oly, a[0], a[1], z[0], z[1], 0.2))
            continue
        for v in inpad:
            if not any(s[5] == v[3] and min(math.hypot(s[0] - v[0], s[1] - v[1]), math.hypot(s[2] - v[0], s[3] - v[1])) < 0.05
                       for ly in CU for s in near(segs[ly], v[0], v[1], v[0], v[1])):
                stubs.append(v[4])
        for s, q in ends:
            # walk the stub away from the pad until it branches or reaches other copper
            chain, cur, at = [s], s, ((s[2], s[3]) if q == (s[0], s[1]) else (s[0], s[1]))
            ok = False
            for _ in range(12):
                nx = [u for u in near(segs[oly], at[0], at[1], at[0], at[1]) if u is not cur and u[5] == cur[5]
                      and min(math.hypot(u[0] - at[0], u[1] - at[1]), math.hypot(u[2] - at[0], u[3] - at[1])) < 0.002]
                vv = [v for v in near(vias, at[0], at[1], at[0], at[1]) if v[3] == cur[5] and math.hypot(v[0] - at[0], v[1] - at[1]) < 0.05]
                pp = [p for p in near(padsl[oly], at[0], at[1], at[0], at[1]) if p[5] != ref and d_rect_pt(p, at[0], at[1]) == 0]
                if pp or len(nx) > 1:
                    ok = True; break
                if vv:
                    others = [u for ly in CU for u in near(segs[ly], at[0], at[1], at[0], at[1]) if u is not cur and u[5] == cur[5]
                              and min(math.hypot(u[0] - at[0], u[1] - at[1]), math.hypot(u[2] - at[0], u[3] - at[1])) < 0.05]
                    if not others:
                        chain.append(vv[0])
                    ok = True; break
                if not nx:
                    ok = True; break
                cur = nx[0]; chain.append(cur)
                at = (cur[2], cur[3]) if math.hypot(cur[0] - at[0], cur[1] - at[1]) < 0.002 else (cur[0], cur[1])
            if ok:
                stubs += [c[6] if len(c) == 8 else c[4] for c in chain]
    stubs = [u for u in stubs if u not in used]
    own |= set(stubs)
    # candidate spots by distance to the nearest rail pin, crowded pins pushed back
    x0, x1 = min(p[0] for p in pins) - limit, max(p[0] for p in pins) + limit
    y0, y1 = min(p[1] for p in pins) - limit, max(p[1] for p in pins) + limit
    cand = []
    x = math.floor(x0 * 4) / 4
    while x <= x1:
        y = math.floor(y0 * 4) / 4
        while y <= y1:
            d, pn = min((math.hypot(px - x, py - y) + 1.2 * crowd[(targets[ref], n)], n) for px, py, n in pins)
            if d < limit and EX0 < x < EX1 and EY0 < y < EY1:
                cand.append((d, x, y, pn))
            y += 0.25
        x += 0.25
    cand.sort()
    got = None
    for d, x, y, pn in cand:
        for back in (True, False):
            ly = OUT[back]
            for horiz in (True, False):
                w, h = (cw, ch) if horiz else (ch, cw)
                cr = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                if any(o[4] != ref and o[0] < cr[2] and cr[0] < o[2] and o[1] < cr[3] and cr[1] < o[3] for o in near(court[back], *cr)):
                    continue
                for sgn in (1, -1):
                    pc = [(x - sgn * hp, y), (x + sgn * hp, y)] if horiz else [(x, y - sgn * hp), (x, y + sgn * hp)]
                    sw, sh = (pw, ph) if horiz else (ph, pw)
                    nets = [rail, 'GND'] if rail != 'GND' else ['GND', 'GND']
                    newv, good, lands = [], True, []
                    for (qx, qy), net in zip(pc, nets):
                        r = (qx - sw / 2, qy - sh / 2, qx + sw / 2, qy + sh / 2)
                        c = pad_check(r, ly, net, own)
                        if c is None:
                            good = False; break
                        if c:
                            lands.append(c)
                        else:
                            if plane_at(net, qx, qy) and via_ok(qx, qy, net, own):
                                newv.append((net, qx, qy))
                            else:
                                good = False; break
                    if good:
                        got = (d, x, y, back, horiz, sgn, pc, newv, pn, lands)
                        break
                if got:
                    break
            if got:
                break
        if got:
            break
    if not got:
        print('%-5s stays: nothing closer than %.1f mm (now %.1f) near %s' % (ref, limit, old, targets[ref]))
        crowd[(targets[ref], min(pins, key=lambda p: math.hypot(p[0] - cx, p[1] - cy))[2])] += 1
        continue
    d, x, y, back, horiz, sgn, pc, newv, pn, lands = got
    killed |= set(stubs)
    used |= set(lands)
    crowd[(targets[ref], pn)] += 1
    pl = list(f.Pads())
    railpad = [p.GetNumber() for p in pl if p.GetNetname() == rail][0]
    gndpad = [p.GetNumber() for p in pl if p.GetNumber() != railpad][0]
    plan[ref] = dict(x=x, y=y, back=back, rot=0 if horiz else 90, pads={railpad: pc[0], gndpad: pc[1]}, vias=newv, kill=stubs, bridges=bridges,
                     old=round(old, 1), new=round(min(math.hypot(px - x, py - y) for px, py, _ in pins), 1), tgt=targets[ref], ox=cx, oy=cy)
    # the new part becomes an obstacle for the ones after it
    w, h = (cw, ch) if horiz else (ch, cw)
    it = (x - w / 2, y - h / 2, x + w / 2, y + h / 2, ref + '*')
    put(court[back], it[0], it[1], it[2], it[3], it)
    sw, sh = (pw, ph) if horiz else (ph, pw)
    for (qx, qy), net in zip(pc, [rail, 'GND']):
        it = (qx - sw / 2, qy - sh / 2, qx + sw / 2, qy + sh / 2, net, ref + '*')
        put(padsl[OUT[back]], it[0], it[1], it[2], it[3], it)
    for net, qx, qy in newv:
        it = (qx, qy, VR, net, 'new')
        put(vias, qx, qy, qx, qy, it)
    print('%-5s %-6s %-10s -> %s  %.1f mm -> %.1f mm  (%.2f,%.2f)%s new vias %d' % (ref, f.GetValue()[:6], rail[-10:], targets[ref], old, plan[ref]['new'], x, y, 'B' if back else 'F', len(newv)))
json.dump(plan, open(sys.argv[4], 'w'), indent=1)
print('planned', len(plan), 'of', len(targets))
