import json
import math
import re
import sys

import pcbnew

import pslib

# placement moves that take low-speed parts out of the stm32 <-> fpga corridor. the plan is a json list of
# steps: {"refs": [...], "to": [x, y], "rigid": bool, "rmax": mm} moves parts (rigid: the whole group is
# translated together, keeping its layout, to the nearest offset where every part fits; otherwise each part
# goes to the nearest free spot around "to"), or {"swap": [refA, refB]} exchanges two parts' positions.
# all routing of the moved parts' signal nets is removed (bga dogbones under U11 / U100 kept), and their
# plane-pad stitching is ripped for planestitch.py to redo. usage: movegrp.py <board> <plan.json>
PCB, PLAN = sys.argv[1], sys.argv[2]
MM = 1e6
FAN = 0.95
b = pcbnew.LoadBoard(PCB)
_E = b.GetBoardEdgesBoundingBox()
EDGE = (_E.GetLeft() / MM + 1.0, _E.GetTop() / MM + 1.0, _E.GetRight() / MM - 1.0, _E.GetBottom() / MM - 1.0)


class P(pslib.Placer):
    def ok(self, f, gap=0.15, ignore=()):
        # also keep every courtyard 1 mm inside the board edge
        c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False, False)
        if bb.GetLeft() / MM < EDGE[0] or bb.GetTop() / MM < EDGE[1] or bb.GetRight() / MM > EDGE[2] or bb.GetBottom() / MM > EDGE[3]:
            return False
        return pslib.Placer.ok(self, f, gap, ignore)


pl = P(b)
zs = b.Zones()
planes = {zs[i].GetNetname() for i in range(len(zs)) if not zs[i].GetIsRuleArea()} | {'GND'}
steps = json.load(open(PLAN))
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
moved = []
for s in steps:
    refs = s['swap'] if 'swap' in s else s['refs']
    moved += refs
# 1. rip: signal nets of every moved part (keep bga dogbones), and the parts' own stitching
balls = {}
for ref in ('U11', 'U100'):
    f = b.FindFootprintByReference(ref)
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        balls.setdefault(p.GetNetname(), []).append((p.GetPosition().x / MM, p.GetPosition().y / MM))
near = lambda n, x, y: any(math.hypot(x - bx, y - by) <= FAN for bx, by in balls.get(n, ()))
nets = set()
for r in moved:
    f = pl.fps[r]
    for k in range(len(f.Pads())):
        n = f.Pads()[k].GetNetname()
        if n and n not in planes and not n.startswith(('+', 'unconnected')):
            nets.add(n)
ts = b.Tracks()
kill = []
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if n not in nets:
        continue
    if t.GetClass() == 'PCB_VIA':
        keep = near(n, t.GetPosition().x / MM, t.GetPosition().y / MM)
    else:
        keep = near(n, t.GetStart().x / MM, t.GetStart().y / MM) and near(n, t.GetEnd().x / MM, t.GetEnd().y / MM)
    if not keep:
        kill.append(t)
for t in kill:
    b.Remove(t)
GRAVE = list(kill)
pl.rip(moved)
print('ripped %d items on %d signal nets of the moved parts' % (len(kill), len(nets)))
# 2. moves
park = lambda f: f.SetPosition(V(10, 10))
for s in steps:
    if 'swap' in s:
        a, z = (pl.fps[r] for r in s['swap'])
        pa, pz, ra, rz = a.GetPosition(), z.GetPosition(), a.GetOrientationDegrees(), z.GetOrientationDegrees()
        a.SetPosition(pz); a.SetOrientationDegrees(rz)
        z.SetPosition(pa); z.SetOrientationDegrees(ra)
        ok = pl.ok(a) and pl.ok(z)
        print('swap %s <-> %s: %s' % (s['swap'][0], s['swap'][1], 'ok' if ok else 'overlaps, check'))
        continue
    fs = [pl.fps[r] for r in s['refs']]
    if s.get('rigid'):
        anchor = fs[0]
        ax, ay = anchor.GetPosition().x / MM, anchor.GetPosition().y / MM
        orig = [(f.GetPosition().x / MM, f.GetPosition().y / MM) for f in fs]
        for f in fs:
            park(f)
        done = None
        for rad in [0.5 * i for i in range(0, int(s.get('rmax', 12) / 0.5))]:
            n = 1 if rad == 0 else max(8, int(2 * math.pi * rad / 0.5))
            for k in range(n):
                dx = s['to'][0] + rad * math.cos(2 * math.pi * k / n) - ax
                dy = s['to'][1] + rad * math.sin(2 * math.pi * k / n) - ay
                good = True
                placed = []
                for f, (x, y) in zip(fs, orig):
                    f.SetPosition(V(x + dx, y + dy))
                    placed.append(f)
                    if not pl.ok(f, ignore=tuple(r for r in s['refs'])):
                        good = False
                        break
                if good:
                    done = (dx, dy)
                    break
                for f in placed:
                    park(f)
            if done:
                break
        if not done:
            for f, (x, y) in zip(fs, orig):
                f.SetPosition(V(x, y))
        print('rigid group of %d (%s...): %s' % (len(fs), s['refs'][0], 'moved by (%.1f, %.1f) mm' % done if done else 'no room, left in place'))
    else:
        for f in fs:
            r = f.GetReference()
            x0, y0 = f.GetPosition().x / MM, f.GetPosition().y / MM
            park(f)
            try:
                got = pl.place(r, s['to'][0], s['to'][1], bottom=f.IsFlipped(), rmax=s.get('rmax', 10))
                print('  %s -> (%.1f, %.1f)' % (r, got[0], got[1]))
            except SystemExit:
                f.SetPosition(V(x0, y0))
                print('  %s: no room within %.0f mm, left in place' % (r, s.get('rmax', 10)))
b.Save(PCB)
