import atexit
import math
import os
import sys

import pcbnew

# after the router: drop the dangling pieces of the connector fans it did not use, drop vias left with
# one layer (except on the poured grounds), check every track is at 0 / 45 / 90 degrees
# usage: finish.py <board.kicad_pcb>
PCB = sys.argv[1]
PRO = os.path.splitext(PCB)[0] + '.kicad_pro'
pro = open(PRO, 'rb').read() if os.path.exists(PRO) else None
if pro is not None:
    atexit.register(lambda: open(PRO, 'wb').write(pro))
b = pcbnew.LoadBoard(PCB)
MM = 1e6
POURED = {'GND', 'FX_GND'}       # loose ends and single layer vias on these may feed a pour


def seg_dist(p, a, z):
    ax, ay, zx, zy = a.x, a.y, z.x, z.y
    dx, dy = zx - ax, zy - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p.x - ax) * dx + (p.y - ay) * dy) / L))
    return math.hypot(p.x - ax - t * dx, p.y - ay - t * dy)


def attached(t, p, tracks, vias):
    # a neighbour that continues from t's other end does not hold this end (short stubs overlap it)
    n, lay = t.GetNetCode(), t.GetLayer()
    q = t.GetEnd() if p == t.GetStart() else t.GetStart()
    for o in tracks:
        if o is t or o.GetNetCode() != n or o.GetLayer() != lay:
            continue
        if q in (o.GetStart(), o.GetEnd()) and seg_dist(p, o.GetStart(), o.GetEnd()) > 0:
            continue
        if seg_dist(p, o.GetStart(), o.GetEnd()) <= o.GetWidth() / 2:
            return True
    for v in vias:
        if v.GetNetCode() == n and math.hypot(p.x - v.GetPosition().x, p.y - v.GetPosition().y) <= v.GetWidth(lay) / 2:
            return True
    for pad in b.GetPads():
        if pad.GetNetCode() == n and pad.IsOnLayer(lay) and pad.HitTest(p):
            return True
    return False


def end_held(t, p, tracks, vias):
    # p meets another track's end, a via or a pad
    for o in tracks:
        if o is t or o.GetNetCode() != t.GetNetCode() or o.GetLayer() != t.GetLayer():
            continue
        if min(math.hypot(p.x - e.x, p.y - e.y) for e in (o.GetStart(), o.GetEnd())) <= 1000:
            return True
    for v in vias:
        if v.GetNetCode() == t.GetNetCode() and math.hypot(p.x - v.GetPosition().x, p.y - v.GetPosition().y) <= \
                v.GetWidth(t.GetLayer()) / 2:
            return True
    return any(pad.GetNetCode() == t.GetNetCode() and pad.IsOnLayer(t.GetLayer()) and pad.HitTest(p)
               for pad in b.GetPads())


def touch_points(t, tracks, vias):
    # where other copper of the net meets t, as fractions along it
    a, z = t.GetStart(), t.GetEnd()
    dx, dy = z.x - a.x, z.y - a.y
    L = dx * dx + dy * dy or 1
    out = []
    pts = [(o.GetStart(), t.GetWidth() / 2) for o in tracks if o is not t] + \
          [(o.GetEnd(), t.GetWidth() / 2) for o in tracks if o is not t] + \
          [(v.GetPosition(), v.GetWidth(t.GetLayer()) / 2) for v in vias]
    for p, r in pts:
        if seg_dist(p, a, z) <= r:
            out.append(max(0.0, min(1.0, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L)))
    return out


removed = trimmed = 0
while True:
    tracks = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
    vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
    dead = []
    for t in tracks:
        if t.GetNetname() in POURED:
            continue
        sa, sz = attached(t, t.GetStart(), tracks, vias), attached(t, t.GetEnd(), tracks, vias)
        if sa and sz:
            continue
        if not sa and not sz:
            dead.append(t)
            continue
        # one loose end: cut back to the last point where something joins, or drop the piece
        same = [o for o in tracks if o.GetNetCode() == t.GetNetCode() and o.GetLayer() == t.GetLayer()]
        vv = [v for v in vias if v.GetNetCode() == t.GetNetCode()]
        fr = touch_points(t, same, vv)
        a, z = t.GetStart(), t.GetEnd()
        if sz:
            fr = [1 - f for f in fr]
            a, z = z, a
        inner = [f for f in fr if f > 0.02]
        if not inner:
            dead.append(t)
            continue
        f = max(inner)
        q = pcbnew.VECTOR2I(int(round(a.x + f * (z.x - a.x))), int(round(a.y + f * (z.y - a.y))))
        if f > 0.98 or q == z:
            continue
        if sz:
            t.SetStart(q)
        else:
            t.SetEnd(q)
        trimmed += 1
    # a via touching copper on one layer only carries nothing
    for v in vias:
        if v.GetNetname() in POURED:
            continue
        layers = {t.GetLayer() for t in tracks if t.GetNetCode() == v.GetNetCode() and
                  seg_dist(v.GetPosition(), t.GetStart(), t.GetEnd()) <= v.GetWidth(pcbnew.F_Cu) / 2}
        layers |= {lay for pad in b.GetPads() if pad.GetNetCode() == v.GetNetCode()
                   for lay in (pcbnew.F_Cu, pcbnew.B_Cu) if pad.IsOnLayer(lay) and pad.HitTest(v.GetPosition())}
        if len(layers) < 2:
            dead.append(v)
    if not dead:
        break
    for t in dead:
        b.Delete(t)
    removed += len(dead)


def unconnected():
    b.BuildConnectivity()
    return b.GetConnectivity().GetUnconnectedCount(False)


# a stub shorter than its width that only grazes the side of another track: kicad calls its end dangling.
# drop it when that does not open a connection
kept = []
base = unconnected()
tracks = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
for t in tracks:
    if t.GetLength() > t.GetWidth() or (end_held(t, t.GetStart(), tracks, vias) and
                                        end_held(t, t.GetEnd(), tracks, vias)):
        continue
    b.Remove(t)
    if unconnected() > base:
        b.Add(t)
    else:
        kept.append(t)
        removed += 1


def pad_at(p, n, lay):
    for pad in b.GetPads():
        if pad.GetNetCode() == n and pad.IsOnLayer(lay) and pad.HitTest(p):
            return pad
    return None


# the router ends tracks on its grid, then joins off-grid pad centres with a short skewed piece: square it
# up inside the pad, or drop it when both its ends are in the same pad
fixed = 0
for t in [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']:
    a, z = t.GetStart(), t.GetEnd()
    ang = math.degrees(math.atan2(z.y - a.y, z.x - a.x)) % 45
    if min(ang, 45 - ang) <= 0.05:
        continue
    pa, pz = pad_at(a, t.GetNetCode(), t.GetLayer()), pad_at(z, t.GetNetCode(), t.GetLayer())
    if pa is not None and pz is not None and pa.m_Uuid.AsString() == pz.m_Uuid.AsString():
        b.Delete(t)
        fixed += 1
        continue
    for pad, keep, end, setp in ((pz, a, z, t.SetEnd), (pa, z, a, t.SetStart)):
        if pad is None:
            continue
        done = False
        for q in (pcbnew.VECTOR2I(end.x, keep.y), pcbnew.VECTOR2I(keep.x, end.y)):
            if pad.HitTest(q) and q != keep:
                setp(q)
                fixed += 1
                done = True
                break
        if done:
            break


def ray_hit(a, d, o):
    # where the ray from a along d meets segment o, or None
    s0, s1 = o.GetStart(), o.GetEnd()
    ex, ey = s1.x - s0.x, s1.y - s0.y
    den = d[0] * ey - d[1] * ex
    if den == 0:
        return None
    k = ((s0.x - a.x) * ey - (s0.y - a.y) * ex) / den
    u = ((s0.x - a.x) * d[1] - (s0.y - a.y) * d[0]) / den
    if k <= 0 or u < 0 or u > 1:
        return None
    return k, pcbnew.VECTOR2I(int(round(a.x + k * d[0])), int(round(a.y + k * d[1])))


# a skewed piece that lands on the side of another track: slide its landing point along that track until
# the piece runs at 0 / 45 / 90
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
for t in [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']:
    a, z = t.GetStart(), t.GetEnd()
    ang = math.degrees(math.atan2(z.y - a.y, z.x - a.x)) % 45
    if min(ang, 45 - ang) <= 0.05:
        continue
    for keep, end, setp in ((a, z, t.SetEnd), (z, a, t.SetStart)):
        hosts = [o for o in b.GetTracks() if o.GetClass() == 'PCB_TRACK' and o != t and
                 o.GetNetCode() == t.GetNetCode() and o.GetLayer() == t.GetLayer() and
                 seg_dist(end, o.GetStart(), o.GetEnd()) <= o.GetWidth() / 2]
        best = None
        for o in hosts:
            for d in DIRS:
                h = ray_hit(keep, d, o)
                if h and (best is None or h[0] < best[0]):
                    best = h + (o,)
        if best:
            setp(best[1])
            # a host that ended where the piece landed is cut back to the new landing point
            o = best[2]
            if o.GetStart() == end:
                o.SetStart(best[1])
            elif o.GetEnd() == end:
                o.SetEnd(best[1])
            fixed += 1
            break

bad = []
for t in b.GetTracks():
    if t.GetClass() != 'PCB_TRACK':
        continue
    dx, dy = t.GetEnd().x - t.GetStart().x, t.GetEnd().y - t.GetStart().y
    a = math.degrees(math.atan2(dy, dx)) % 45
    if min(a, 45 - a) > 0.05 and math.hypot(dx, dy) > 1000:
        bad.append((t.GetNetname(), round(t.GetStart().x / MM, 3), round(t.GetStart().y / MM, 3)))
b.Save(PCB)
print('removed %d dangling items, trimmed %d, squared %d pad entries, %d tracks off 0/45/90 %s'
      % (removed, trimmed, fixed, len(bad), bad[:5]))
