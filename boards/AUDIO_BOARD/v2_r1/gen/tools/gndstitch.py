import json
import math
import sys

import pcbnew

# drop a ground via beside every pad or track end that drc reports as cut off from its ground pour; the inner
# layers are solid ground planes, so one via closes it. usage: gndstitch.py <board> <drc.json>
PCB, DRC = sys.argv[1:3]
MM = 1e6
b = pcbnew.LoadBoard(PCB)
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
VD, DR, CLR, W = 0.6, 0.3, 0.2, 0.3
obst = []                                   # (x0, y0, x1, y1, half width, net)
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        obst.append((p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetNetname()))
    else:
        s, e = t.GetStart(), t.GetEnd()
        obst.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2, t.GetNetname()))
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        r = math.hypot(bb.GetWidth(), bb.GetHeight()) / MM / 2
        c = p.GetPosition()
        obst.append((c.x / MM, c.y / MM, c.x / MM, c.y / MM, r, p.GetNetname()))
edge = [d.GetBoundingBox() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]


def dist(px, py, o):
    x0, y0, x1, y1 = o[:4]
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
    return math.hypot(px - x0 - t * dx, py - y0 - t * dy) - o[4]


def free(x, y, net):
    for o in obst:
        if o[5] != net and abs(o[0] - x) < 8 and abs(o[1] - y) < 8 or o[5] != net and abs(o[2] - x) < 8 and abs(o[3] - y) < 8:
            if dist(x, y, o) < VD / 2 + CLR + 0.05:
                return False
    for e in edge:
        if e.GetLeft() / MM - 0.9 < x < e.GetRight() / MM + 0.9 and e.GetTop() / MM - 0.9 < y < e.GetBottom() / MM + 0.9:
            if not (e.GetLeft() / MM + 0.9 < x < e.GetRight() / MM - 0.9 and e.GetTop() / MM + 0.9 < y < e.GetBottom() / MM - 0.9):
                return False
    return True


def clear_path(x0, y0, x1, y1, net):
    n = max(8, int(math.hypot(x1 - x0, y1 - y0) / 0.15))
    for k in range(2, n):
        px, py = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        if any(o[5] != net and dist(px, py, o) < W / 2 + CLR for o in obst if abs(o[0] - px) < 8 and abs(o[1] - py) < 8):
            return False
    return True


d = json.load(open(DRC))
spots = []
for u in d['unconnected_items']:
    for it in u['items']:
        if 'GND' in it['description'] and not it['description'].startswith('Zone'):
            spots.append((it['pos']['x'], it['pos']['y'], it['description']))
done = miss = 0
mine = []
seen = set()
for x, y, desc in spots:
    if (x, y) in seen:
        continue
    seen.add((x, y))
    net = desc.split('[')[1].split(']')[0]
    ni = b.FindNet(net)
    layer = pcbnew.B_Cu if ' on B.Cu' in desc else pcbnew.F_Cu
    ok = False
    for r in (0.9, 1.1, 1.3, 1.6, 1.9, 2.2, 2.6, 3.0, 3.5, 4.0, 4.6, 5.2):
        for a in range(0, 360, 45):
            vx, vy = round((x + r * math.cos(math.radians(a))) * 20) / 20, round((y + r * math.sin(math.radians(a))) * 20) / 20
            if free(vx, vy, net) and clear_path(x, y, vx, vy, net):
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(V(vx, vy))
                v.SetWidth(pcbnew.F_Cu, int(VD * MM))
                v.SetDrill(int(DR * MM))
                v.SetNet(ni)
                b.Add(v)
                mine.append(v.m_Uuid.AsString())
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(V(x, y))
                t.SetEnd(V(vx, vy))
                t.SetWidth(int(W * MM))
                t.SetLayer(layer)
                t.SetNet(ni)
                b.Add(t)
                mine.append(t.m_Uuid.AsString())
                obst.append((vx, vy, vx, vy, VD / 2, net))
                ok = True
                break
        if ok:
            break
    done += ok
    miss += not ok
b.Save(PCB)
open(PCB + '.stitch', 'a').write('\n'.join(mine) + '\n')
print('ground vias added: %d, no room: %d' % (done, miss))
