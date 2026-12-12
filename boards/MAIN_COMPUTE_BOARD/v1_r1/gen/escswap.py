import json
import math
import re
import sys

import numpy as np
import pcbnew

# fan-out rework under a bga: balls whose nets are still open and have no way out get an escape channel
# (half-cell hop from the dogbone via onto a ball line, straight to the package edge, 0.1 mm, one inner or
# bottom layer). if every channel of a ball is taken, a channel blocked by exactly one other net's escape
# is taken over and that other escape is re-laid in a free channel as near its old exit as possible
# (one level of rip-up). dogbones, vias and pads are never moved. moved escapes are left to be rejoined
# to their outside copper by the router. usage: escswap.py <board 10.0> <ref> <drc.json> <report.json>
PCB, REF, DRC, REPORT = sys.argv[1:5]
MM = 1e6
W, CLR = 0.1, 0.09
b = pcbnew.LoadBoard(PCB)
f = b.FindFootprintByReference(REF)
PITCH = 0.8 if REF == 'U11' else 1.0
c = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
X0, Y0, X1, Y1 = c.GetLeft() / MM, c.GetTop() / MM, c.GetRight() / MM, c.GetBottom() / MM
LAYS = [pcbnew.In2_Cu, pcbnew.In5_Cu, pcbnew.B_Cu]
inb = lambda x, y, m=0.3: X0 - m < x < X1 + m and Y0 - m < y < Y1 + m

segs, vias, pads = [], [], []
ts = b.Tracks()
for i in range(len(ts)):
    t = ts[i]
    if t.GetClass() == 'PCB_VIA':
        x, y = t.GetPosition().x / MM, t.GetPosition().y / MM
        if inb(x, y, 1.5):
            vias.append(dict(x=x, y=y, r=pcbnew.Cast_to_PCB_VIA(t).GetWidth(pcbnew.F_Cu) / 2 / MM, net=t.GetNetname(), obj=t))
    else:
        a = (t.GetStart().x / MM, t.GetStart().y / MM)
        z = (t.GetEnd().x / MM, t.GetEnd().y / MM)
        if inb(*a, 1.5) or inb(*z, 1.5):
            segs.append(dict(a=a, z=z, hw=t.GetWidth() / 2 / MM, net=t.GetNetname(), ly=t.GetLayer(), obj=t, dead=False))
for g in b.Footprints():
    for p in g.Pads():
        x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
        if inb(x, y, 2.0):
            bb = p.GetBoundingBox()
            th = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            pads.append(dict(x=bb.GetCenter().x / MM, y=bb.GetCenter().y / MM, hx=bb.GetWidth() / 2 / MM, hy=bb.GetHeight() / 2 / MM,
                             net=p.GetNetname(), lys=None if th else {ly for ly in LAYS + [pcbnew.F_Cu] if p.IsOnLayer(ly)}))
balls = {p.GetNetname(): (p.GetPosition().x / MM, p.GetPosition().y / MM, p) for p in f.Pads() if p.GetNetname()}


def dogbone(net):
    bx, by, _ = balls[net]
    vs = [v for v in vias if v['net'] == net and math.hypot(v['x'] - bx, v['y'] - by) < 0.95]
    return min(vs, key=lambda v: math.hypot(v['x'] - bx, v['y'] - by)) if vs else None


def escape_of(net):
    # the net's copper inside the outline beyond its dogbone: (tracks, movable)
    bx, by, bp = balls[net]
    dv = dogbone(net)
    out = []
    for s in segs:
        if s['net'] != net or s['dead'] or not (inb(*s['a']) and inb(*s['z'])):
            continue
        if s['ly'] == pcbnew.F_Cu and (math.hypot(s['a'][0] - bx, s['a'][1] - by) < 0.25 or math.hypot(s['z'][0] - bx, s['z'][1] - by) < 0.25):
            continue
        out.append(s)
    extra = [v for v in vias if v['net'] == net and v is not dv and inb(v['x'], v['y'])]
    return out, (dv is not None and not extra and all(s['ly'] in LAYS for s in out))


def samples(pts, skip):
    xs, ys, d = [], [], 0.0
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        n = max(2, int(L / 0.04) + 1)
        for k in range(n + 1):
            if d + L * k / n >= skip:
                xs.append(xa + (xb - xa) * k / n)
                ys.append(ya + (yb - ya) * k / n)
        d += L
    return np.array(xs), np.array(ys)


def blockers(pts, ly, net, skip=0.22):
    px, py = samples(pts, skip)
    if not len(px):
        return {}
    lo = (px.min() - 0.6, py.min() - 0.6, px.max() + 0.6, py.max() + 0.6)
    res = {}
    for s in segs:
        if s['dead'] or s['net'] == net or s['ly'] != ly:
            continue
        (ax, ay), (zx, zy) = s['a'], s['z']
        if max(ax, zx) < lo[0] or min(ax, zx) > lo[2] or max(ay, zy) < lo[1] or min(ay, zy) > lo[3]:
            continue
        dx, dy = zx - ax, zy - ay
        L2 = dx * dx + dy * dy
        k = np.zeros(len(px)) if L2 == 0 else np.clip(((px - ax) * dx + (py - ay) * dy) / L2, 0, 1)
        if np.hypot(px - ax - k * dx, py - ay - k * dy).min() < W / 2 + s['hw'] + CLR - 1e-4:
            res.setdefault(s['net'], set()).add('t')
            res.setdefault(('segs', s['net']), []).append(s)
    for v in vias:
        if v['net'] != net and lo[0] < v['x'] < lo[2] and lo[1] < v['y'] < lo[3] and np.hypot(px - v['x'], py - v['y']).min() < W / 2 + v['r'] + CLR - 1e-4:
            res.setdefault(v['net'], set()).add('v')
    for p in pads:
        if p['net'] == net or (p['lys'] is not None and ly not in p['lys']):
            continue
        if p['x'] + p['hx'] < lo[0] or p['x'] - p['hx'] > lo[2] or p['y'] + p['hy'] < lo[1] or p['y'] - p['hy'] > lo[3]:
            continue
        d = np.hypot(np.maximum(np.abs(px - p['x']) - p['hx'], 0), np.maximum(np.abs(py - p['y']) - p['hy'], 0)).min()
        if d < W / 2 + CLR - 1e-4:
            res.setdefault(p['net'] or '?', set()).add('p')
    return res


def candidates(v):
    # under the 1.0 mm fpga a channel between two via rows holds two 0.1 mm tracks: lines 0.1 mm either side
    # of the ball line are tried as well as the ball line itself
    h = PITCH / 2
    out = []
    for s in 'NSEW':
        for k in (1, 3, 5):
            for off in ((0.0, -0.1, 0.1) if PITCH >= 1.0 else (0.0,)):
                L = k * h + off
                for sg in (-1, 1):
                    if s in 'EW':
                        dx = 1 if s == 'E' else -1
                        hop = (v[0] + dx * L, v[1] + sg * L)
                        end = (X1 - 0.1 if s == 'E' else X0 + 0.1, hop[1])
                    else:
                        dy = 1 if s == 'S' else -1
                        hop = (v[0] + sg * L, v[1] + dy * L)
                        end = (hop[0], Y1 - 0.1 if s == 'S' else Y0 + 0.1)
                    if X0 < hop[0] < X1 and Y0 < hop[1] < Y1:
                        out.append((math.hypot(end[0] - v[0], end[1] - v[1]) + k * 0.3 + abs(off), s, [v, hop, end]))
    return sorted(out)


def add(net, ly, pts, temp=False):
    new = []
    for a, z in zip(pts, pts[1:]):
        s = dict(a=a, z=z, hw=W / 2, net=net, ly=ly, obj=None, dead=False)
        segs.append(s)
        new.append(s)
    return new


def commit(new):
    for s in new:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(int(round(s['a'][0] * MM)), int(round(s['a'][1] * MM))))
        t.SetEnd(pcbnew.VECTOR2I(int(round(s['z'][0] * MM)), int(round(s['z'][1] * MM))))
        t.SetWidth(int(W * MM))
        t.SetLayer(s['ly'])
        t.SetNet(b.FindNet(s['net']))
        b.Add(t)
        s['obj'] = t


d = json.load(open(DRC))
opn = set()
for u in d['unconnected_items']:
    for i in u['items']:
        m = re.search(r'\[([^\]]+)\]', i['description'])
        if m and inb(i['pos']['x'], i['pos']['y'], 0.0):
            opn.add(m.group(1))
todo, novia = [], []
for n in sorted(opn):
    if n not in balls or re.match(r'^(GND|\+|VCC|VADJ$)', n):
        continue
    esc, _ = escape_of(n)
    if esc:
        continue
    dv = dogbone(n)
    (todo if dv else novia).append(n)
depth = lambda n: min(balls[n][0] - X0, X1 - balls[n][0], balls[n][1] - Y0, Y1 - balls[n][1])
todo.sort(key=lambda n: -depth(n))
locked = set()
rep = dict(direct=[], swapped=[], failed=[], novia=novia)
for n in todo:
    dv = dogbone(n)
    v = (dv['x'], dv['y'])
    done = False
    swaps = []
    for cost, side, pts in candidates(v):
        for ly in LAYS:
            bl = blockers(pts, ly, n)
            nets = [k for k in bl if isinstance(k, str)]
            if not nets:
                commit(add(n, ly, pts))
                locked.add(n)
                rep['direct'].append(dict(net=n, layer=b.GetLayerName(ly), side=side))
                done = True
                break
            if len(nets) == 1 and bl[nets[0]] == {'t'} and nets[0] in balls and nets[0] not in locked:
                swaps.append((cost, side, pts, ly, nets[0], bl[('segs', nets[0])]))
        if done:
            break
    if done:
        continue
    for cost, side, pts, ly, e, hit in swaps:
        esc, movable = escape_of(e)
        if not movable or not esc or any(h not in esc for h in hit):
            continue
        ev = dogbone(e)
        ends = [q for s in esc for q in (s['a'], s['z'])]
        ox = max(ends, key=lambda q: math.hypot(q[0] - ev['x'], q[1] - ev['y']))
        oly = [s['ly'] for s in esc if ox in (s['a'], s['z'])][0]
        for s in esc:
            s['dead'] = True
        mine = add(n, ly, pts)
        got = None
        opts = []
        for c2, s2, p2 in candidates((ev['x'], ev['y'])):
            for l2 in LAYS:
                opts.append((math.hypot(p2[-1][0] - ox[0], p2[-1][1] - ox[1]) + (0 if l2 == oly else 4.0), s2, p2, l2))
        for dist, s2, p2, l2 in sorted(opts, key=lambda o: o[0]):
            if dist > 12:
                break
            if not [k for k in blockers(p2, l2, e) if isinstance(k, str)]:
                got = (s2, p2, l2, dist)
                break
        if got:
            for s in esc:
                b.Remove(s['obj'])
            commit(mine)
            commit(add(e, got[2], got[1]))
            locked.update((n, e))
            rep['swapped'].append(dict(net=n, layer=b.GetLayerName(ly), side=side, moved=e, moved_to=b.GetLayerName(got[2]), exit_shift=round(got[3], 2)))
            done = True
            break
        for s in esc:
            s['dead'] = False
        for s in mine:
            segs.remove(s)
    if not done:
        rep['failed'].append(n)
b.Save(PCB)
json.dump(rep, open(REPORT, 'w'), indent=1)
print('%s: %d open balls without an escape (%d more have no dogbone via: %s)' % (REF, len(todo), len(novia), ' '.join(novia)))
print('  escaped in a free channel: %d  %s' % (len(rep['direct']), ' '.join(x['net'] for x in rep['direct'])))
print('  escaped by moving one other escape: %d  %s' % (len(rep['swapped']), ' '.join('%s(moved %s %.1f mm)' % (x['net'], x['moved'], x['exit_shift']) for x in rep['swapped'])))
print('  still no way out: %d  %s' % (len(rep['failed']), ' '.join(rep['failed'])))
