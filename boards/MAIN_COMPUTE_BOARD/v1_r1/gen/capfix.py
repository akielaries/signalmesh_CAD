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
REACH, RMAX, STEP = 0.8, 8.0, 0.1
STUB = 0.25          # stub width (decap connection, short and wide)
b = pcbnew.LoadBoard(PCB)
pl = pslib.Placer(b)
rt = pslib.Router(PCB, [])
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
GRAVE = []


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
            if proute.via_spot_exact(rt.bd, q[0], q[1], n, r=0.2, clr=0.15):
                return q
    return None


def plan(f):
    # for the cap at its current trial position: how each pad connects, or None if one cannot
    out = []
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        x, y, n = p.GetPosition().x / MM, p.GetPosition().y / MM, p.GetNetname()
        ov = own_vias(n, x, y)
        if ov:
            out.append(('stub', p, ov[0][1], ov[0][2]))
            continue
        q = via_spot(n, x, y)
        if not q:
            return None
        out.append(('via', p, q[0], q[1]))
    return out


report = []
for ref in REFS:
    f = pl.fps.get(ref)
    if f is None:
        continue
    x0, y0, r0 = f.GetPosition().x / MM, f.GetPosition().y / MM, f.GetOrientationDegrees()
    pl.rip([ref])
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
                if not pl.ok(f):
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
        report.append('%s: no spot within %.0f mm, left in place' % (ref, RMAX))
        continue
    x, y, rot, pp = best
    f.SetPosition(V(x, y))
    f.SetOrientationDegrees(rot)
    lay = pcbnew.B_Cu
    for kind, p, vx, vy in pp:
        n = p.GetNetname()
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
    report.append('%s: moved %.1f mm (%s)' % (ref, math.hypot(x - x0, y - y0), ', '.join('%s %s' % (k, p.GetNumber()) for k, p, _, _ in pp)))
b.Save(PCB)
print('\n'.join(report))
