import math
import re
import sys

import pcbnew

import negroute
import pslib

# re-space a hand-laid bundle to the class rules without changing its course: for each net, the segments
# inside the bga escape areas (U11 / U100 courtyards and the STM32_ESC / FPGA_ESC strips) are kept as laid;
# the open-board part is removed and all the bundle's nets are routed together on the same layer, inside a
# channel round the original path, at WIDTH / CLR (0.127 / 0.127 for SE50), so they lie side by side at
# the full pitch. usage: bundlefix.py <board> <net regex> [layer]
PCB, PAT = sys.argv[1], re.compile(sys.argv[2])
LY = sys.argv[3] if len(sys.argv) > 3 else 'B.Cu'
WIDTH, CLR, MARGIN = 0.127, 0.127, float(__import__("os").environ.get("MARGIN", "1.5"))
MM = 1e6
b = pcbnew.LoadBoard(PCB)
L = b.GetLayerID(LY)
zs = b.Zones()
esc = [zs[i].Outline() for i in range(len(zs)) if zs[i].GetIsRuleArea() and zs[i].GetZoneName() in ('STM32_ESC', 'FPGA_ESC')]
crt = []
for r in ('U100', 'U11'):
    f = b.FindFootprintByReference(r)
    crt.append(f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd))
inside = lambda p: any(c.Contains(p) for c in crt) or any(o.Contains(p) for o in esc)
key = lambda p: (p.x // 1000, p.y // 1000)
ts = b.Tracks()
nets = sorted({ts[i].GetNetname() for i in range(len(ts)) if PAT.search(ts[i].GetNetname())})
kill, legs, path_pts = [], [], []
for n in nets:
    segs = [ts[i] for i in range(len(ts)) if ts[i].GetNetname() == n and ts[i].GetClass() == 'PCB_TRACK' and ts[i].GetLayer() == L]
    keep = [s for s in segs if inside(s.GetStart()) and inside(s.GetEnd())]
    gone = [s for s in segs if s not in keep]
    if not gone:
        continue
    kept_pts = {key(p) for s in keep for p in (s.GetStart(), s.GetEnd())}
    vias = {key(ts[i].GetPosition()) for i in range(len(ts)) if ts[i].GetNetname() == n and ts[i].GetClass() == 'PCB_VIA'}
    # the cut points: where the removed run met kept copper (an escape segment or a via)
    deg = {}
    for s in gone:
        for p in (s.GetStart(), s.GetEnd()):
            deg[key(p)] = deg.get(key(p), 0) + 1
            path_pts.append((p.x / MM, p.y / MM))
    cuts = [k for k in deg if k in kept_pts or k in vias or deg[k] == 1]
    cuts = sorted(set(cuts))
    if len(cuts) != 2:
        print('%-8s skipped: %d cut points' % (n, len(cuts)))
        continue
    kill += gone
    a, z = [(k[0] / 1000.0, k[1] / 1000.0) for k in cuts]
    legs.append({'net': n, 'a': a, 'b': z, 'ly': LY})
for t in kill:
    b.Remove(t)
GRAVE = kill
b.Save(PCB)
xs = [p[0] for p in path_pts]
ys = [p[1] for p in path_pts]
win = (min(xs) - MARGIN, min(ys) - MARGIN, max(xs) + MARGIN, max(ys) + MARGIN)
r = pslib.Router(PCB, ['U11', 'U100'])
r.clr = CLR
left = negroute.negotiate(r.bd, legs, win, {LY: WIDTH}, {LY: 1.0}, iters=int(__import__("os").environ.get("ITERS", "40")), clr=CLR, neck=float(__import__("os").environ.get("NECK", "0.127")), log=lambda s: print(s, flush=True))
r.bd.save()
print('bundle %s on %s: %d of %d nets re-laid at %.3f / %.3f mm' % (sys.argv[2], LY, len(legs) - len(left), len(legs), WIDTH, CLR))
