import math
import sys

import pcbnew

import proute
import pslib

# move backside decaps off other nets' vias: each named cap goes to the nearest bottom-side spot where both
# pads clear all other-net copper (placer check, 0.15 mm) and each pad reaches a via of its own net, either
# an existing one within REACH (joined with a short stub) or a new via spot within 1 mm (via + stub added).
# the search grows outward from the cap's current position up to RMAX, so caps stay as close as the via
# field allows. usage: capfix.py <board> REF [REF ...]
PCB, REFS = sys.argv[1], sys.argv[2:]
MM = 1e6
REACH, RMAX, STEP = 0.8, float(__import__("os").environ.get("RMAX", "8.0")), 0.1
STUB = 0.25          # stub width (decap connection, short and wide)
b = pcbnew.LoadBoard(PCB)
pl = pslib.Placer(b)
rt = pslib.Router(PCB, [])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
_zs = b.Zones()
POURS = [(_zs[i].GetNetname(), _zs[i]) for i in range(len(_zs)) if not _zs[i].GetIsRuleArea() and _zs[i].IsFilled()]


def reaches(n, x, y):
    p = pcbnew.VECTOR2I(int(round(x * 1e6)), int(round(y * 1e6)))
    for zn, z in POURS:
        if zn != n:
            continue
        for ly in z.GetLayerSet().CuStack():
            if z.HitTestFilledArea(ly, p):
                return True
    return False
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
GRAVE = []


import numpy as np
VA = np.array([(vx, vy, vr) for vx, vy, vr, vn in pl.vias]) if pl.vias else np.zeros((0, 3))
VN = np.array([vn for vx, vy, vr, vn in pl.vias])
TB = [(x1, y1, x2, y2, hw, tn) for l, x1, y1, x2, y2, hw, tn in pl.tracks if l == pcbnew.B_Cu]
TA = np.array([t[:5] for t in TB]) if TB else np.zeros((0, 5))
TN = np.array([t[5] for t in TB])
GAP = 0.15


def copper_ok(f):
    # every pad (as its bounding box, grown by GAP) must clear other nets' vias and bottom tracks
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        px, py, nn = p.GetPosition().x / MM, p.GetPosition().y / MM, p.GetNetname()
        bb = p.GetBoundingBox()
        hx, hy = bb.GetWidth() / MM / 2 + GAP, bb.GetHeight() / MM / 2 + GAP
        if len(VA):
            m = (VN != nn) & (np.abs(VA[:, 0] - px) < hx + VA[:, 2]) & (np.abs(VA[:, 1] - py) < hy + VA[:, 2])
            if m.any():
                return False
        if len(TA):
            sel = (TN != nn) & (np.minimum(TA[:, 0], TA[:, 2]) < px + hx + 0.5) & (np.maximum(TA[:, 0], TA[:, 2]) > px - hx - 0.5) & \
                  (np.minimum(TA[:, 1], TA[:, 3]) < py + hy + 0.5) & (np.maximum(TA[:, 1], TA[:, 3]) > py - hy - 0.5)
            for x1, y1, x2, y2, hw in TA[sel]:
                dx, dy = x2 - x1, y2 - y1
                L2 = dx * dx + dy * dy
                u = 0 if L2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
                if math.hypot(px - x1 - u * dx, py - y1 - u * dy) < max(hx, hy) + hw:
                    return False
    return True


def refresh():
    # rebuild the copper lists from the board (placer.rip removes items from the board, not from its lists)
    global VA, VN, TA, TN
    ts = b.Tracks()
    pl.vias = []
    pl.tracks = []
    for i in range(len(ts)):
        q = ts[i]
        if q.GetClass() == 'PCB_VIA':
            pl.vias.append((q.GetPosition().x / MM, q.GetPosition().y / MM, q.Cast().GetWidth(pcbnew.F_Cu) / 2 / MM, q.GetNetname()))
        else:
            pl.tracks.append((q.GetLayer(), q.GetStart().x / MM, q.GetStart().y / MM, q.GetEnd().x / MM, q.GetEnd().y / MM, q.GetWidth() / 2 / MM, q.GetNetname()))
    VA = np.array([v[:3] for v in pl.vias]) if pl.vias else np.zeros((0, 3))
    VN = np.array([v[3] for v in pl.vias])
    tb = [q for q in pl.tracks if q[0] == pcbnew.B_Cu]
    TA = np.array([q[1:6] for q in tb]) if tb else np.zeros((0, 5))
    TN = np.array([q[6] for q in tb])


def stub_ok(x1, y1, x2, y2, nn):
    # the pad-to-via stub must clear other nets' vias and bottom tracks
    hw = STUB / 2 + GAP
    def d_seg(px, py):
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        u = 0 if L2 == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
        return math.hypot(px - x1 - u * dx, py - y1 - u * dy)
    if len(VA):
        near = (VN != nn) & (np.abs(VA[:, 0] - (x1 + x2) / 2) < 1.5) & (np.abs(VA[:, 1] - (y1 + y2) / 2) < 1.5)
        for vx, vy, vr in VA[near]:
            if d_seg(vx, vy) < vr + hw:
                return False
    if len(TA):
        near = (TN != nn) & (np.abs((TA[:, 0] + TA[:, 2]) / 2 - (x1 + x2) / 2) < 3) & (np.abs((TA[:, 1] + TA[:, 3]) / 2 - (y1 + y2) / 2) < 3)
        for a1, b1, a2, b2, thw in TA[near]:
            for k in range(9):
                px, py = a1 + (a2 - a1) * k / 8, b1 + (b2 - b1) * k / 8
                if d_seg(px, py) < thw + hw:
                    return False
    return True


def own_vias(n, x, y):
    out = []
    for vx, vy, vr, vn in pl.vias:
        if vn == n and math.hypot(vx - x, vy - y) <= REACH:
            out.append((math.hypot(vx - x, vy - y), vx, vy))
    return sorted(out)


def via_spot(n, x, y):
    for r in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        for k in range(16):
            a = 2 * math.pi * k / 16
            q = (x + r * math.cos(a), y + r * math.sin(a))
            if proute.via_spot_exact(rt.bd, q[0], q[1], n, r=0.2, clr=0.15) and reaches(n, q[0], q[1]):
                return q
    return None


def clears_own_pads(f, p, x1, y1, x2, y2, rad):
    # a pad's via or stub must also clear the cap's other pads (on other nets)
    for k in range(len(f.Pads())):
        o = f.Pads()[k]
        if o.GetNetname() == p.GetNetname():
            continue
        ox, oy = o.GetPosition().x / MM, o.GetPosition().y / MM
        bb = o.GetBoundingBox()
        hx, hy = bb.GetWidth() / MM / 2, bb.GetHeight() / MM / 2
        for s in range(11):
            px, py = x1 + (x2 - x1) * s / 10, y1 + (y2 - y1) * s / 10
            if abs(px - ox) < hx + rad + GAP and abs(py - oy) < hy + rad + GAP:
                return False
    return True


def plan(f):
    # for the cap at its current trial position: how each pad connects, or None if one cannot
    out = []
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        x, y, n = p.GetPosition().x / MM, p.GetPosition().y / MM, p.GetNetname()
        ov = [v for v in own_vias(n, x, y) if stub_ok(x, y, v[1], v[2], n) and clears_own_pads(f, p, x, y, v[1], v[2], STUB / 2)]
        if ov:
            out.append(('stub', p, ov[0][1], ov[0][2]))
            continue
        q = via_spot(n, x, y)
        if not q or not stub_ok(x, y, q[0], q[1], n) or not clears_own_pads(f, p, x, y, q[0], q[1], STUB / 2) \
                or not clears_own_pads(f, p, q[0], q[1], q[0], q[1], 0.2):
            # RELAX: a power pad may be left for the router (GND pads always need their via here)
            if __import__('os').environ.get('RELAX') == '1' and n != 'GND':
                out.append(('none', p, None, None))
                continue
            return None
        out.append(('via', p, q[0], q[1]))
    return out


report = []
for ref in REFS:
    f = pl.fps.get(ref)
    if f is None:
        continue
    x0, y0, r0 = f.GetPosition().x / MM, f.GetPosition().y / MM, f.GetOrientationDegrees()
    ripped = []
    pads = [(f.Pads()[k].GetPosition(), f.Pads()[k].GetNetname(), f.Pads()[k].GetBoundingBox()) for k in range(len(f.Pads()))]
    tsx = b.Tracks()
    allt = [tsx[i] for i in range(len(tsx))]
    for pp_, pn, pb in pads:
        for q in allt:
            if q.GetClass() != 'PCB_TRACK' or q.GetNetname() != pn or q.GetLayer() != pcbnew.B_Cu:
                continue
            for e, o_ in ((q.GetStart(), q.GetEnd()), (q.GetEnd(), q.GetStart())):
                if pb.Contains(e) and q not in ripped:
                    ripped.append(q)
                    for v in allt:
                        if v.GetClass() == 'PCB_VIA' and v.GetNetname() == pn and math.hypot(v.GetPosition().x - o_.x, v.GetPosition().y - o_.y) < 20000 and v not in ripped:
                            # only a via that nothing else uses
                            users = [w for w in allt if w.GetClass() == 'PCB_TRACK' and w.GetNetname() == pn and w is not q and
                                     (math.hypot(w.GetStart().x - v.GetPosition().x, w.GetStart().y - v.GetPosition().y) < 20000 or
                                      math.hypot(w.GetEnd().x - v.GetPosition().x, w.GetEnd().y - v.GetPosition().y) < 20000)]
                            if not users:
                                ripped.append(v)
    for q in ripped:
        b.Remove(q)
    GRAVE.extend(ripped)
    refresh()
    best = None
    rad = 0.0
    while rad <= RMAX and best is None:
        n = 1 if rad == 0 else max(8, int(2 * math.pi * rad / STEP))
        for k in range(n):
            x = x0 + rad * math.cos(2 * math.pi * k / n)
            y = y0 + rad * math.sin(2 * math.pi * k / n)
            for rot in (r0, r0 + 90):
                f.SetOrientationDegrees(rot % 360)
                f.SetPosition(V(x, y))
                if not copper_ok(f) or not pl.ok(f):
                    continue
                pp = plan(f)
                if pp is not None:
                    best = (x, y, rot % 360, pp)
                    break
            if best:
                break
        rad += STEP * 2
    if best is None:
        f.SetPosition(V(x0, y0))
        f.SetOrientationDegrees(r0)
        for q in ripped:
            b.Add(q)
        refresh()
        report.append('%s: no spot within %.0f mm, left in place' % (ref, RMAX))
        print(report[-1], flush=True)
        continue
    x, y, rot, pp = best
    f.SetPosition(V(x, y))
    f.SetOrientationDegrees(rot)
    lay = pcbnew.B_Cu
    for kind, p, vx, vy in pp:
        n = p.GetNetname()
        if kind == 'none':
            continue
        if kind == 'via':
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(V(vx, vy))
            v.SetWidth(int(0.4 * MM))
            v.SetDrill(int(0.2 * MM))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetNet(b.FindNet(n))
            b.Add(v)
            GRAVE.append(v)
            pl.vias.append((vx, vy, 0.2, n))
            VA = np.vstack([VA, [vx, vy, 0.2]]); VN = np.append(VN, n)
            rt.bd.vias.append((vx, vy, 0.2, n))
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(p.GetPosition())
        t.SetEnd(V(vx, vy))
        t.SetWidth(int(STUB * MM))
        t.SetLayer(lay)
        t.SetNet(b.FindNet(n))
        b.Add(t)
        GRAVE.append(t)
        pl.tracks.append((lay, p.GetPosition().x / MM, p.GetPosition().y / MM, vx, vy, STUB / 2, n))
        TA = np.vstack([TA, [p.GetPosition().x / MM, p.GetPosition().y / MM, vx, vy, STUB / 2]]); TN = np.append(TN, n)
    report.append('%s: moved %.1f mm (%s)' % (ref, math.hypot(x - x0, y - y0), ', '.join('%s %s' % (k, p.GetNumber()) for k, p, _, _ in pp)))
    print(report[-1], flush=True)
    b.Save(PCB)
b.Save(PCB)
print('\n'.join(report))
