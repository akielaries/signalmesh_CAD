import os
import collections
import math
import re
import sys

import pcbnew

# tidy pass on existing copper, no re-routing: (1) remove vias on signal nets whose tracks all sit on one
# layer and that touch no pad (the via does nothing), (2) merge chains of collinear same-width segments that
# meet with nothing else at the joint. power and plane nets are left alone. usage: tidy.py <board>
PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|/POWER/)')
# env TIDY_SKIP: regex on the short net name, those nets are not touched (coupled pairs, ddr)
SKIP = re.compile(os.environ['TIDY_SKIP']) if os.environ.get('TIDY_SKIP') else None
# everything is read up front: pcbnew hands back untyped points once items have been removed
S = [[t, t.GetNetname(), t.GetLayer(), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth()]
     for t in b.Tracks() if t.GetClass() != 'PCB_VIA' and not (SKIP and SKIP.search(t.GetNetname().split('/')[-1]))]
VI = [(t, t.GetNetname(), (t.GetPosition().x, t.GetPosition().y)) for t in b.Tracks()
      if t.GetClass() == 'PCB_VIA' and not (SKIP and SKIP.search(t.GetNetname().split('/')[-1]))]
padpts = set()
for f in b.GetFootprints():
    for p in f.Pads():
        padpts.add((p.GetNetname(), p.GetPosition().x, p.GetPosition().y))
at = collections.defaultdict(list)
for r in S:
    for p in (r[3], r[4]):
        at[(r[1],) + p].append(r)
kill, viapts = [], set()
for v, n, p in VI:
    short = n.split('/')[-1]
    rs = at.get((n,) + p, [])
    if not os.environ.get('TIDY_NOVIA') and not (POWER.search(short) or POWER.search(n)) and len(rs) >= 2 and len({r[2] for r in rs}) == 1 and (n,) + p not in padpts:
        kill.append(v)
    else:
        viapts.add((n,) + p)


def ang(a, z):
    return math.atan2(z[1] - a[1], z[0] - a[0])


alive = {id(r): r for r in S}
merged = 0
changed = True
while changed:
    changed = False
    by = collections.defaultdict(list)
    for r in alive.values():
        for p in (r[3], r[4]):
            by[(r[1], r[2]) + p].append(r)
    used = set()
    for (n, ly, x, y), rs in by.items():
        if len(rs) != 2 or (n, x, y) in padpts or (n, x, y) in viapts:
            continue
        a, c = rs
        if id(a) in used or id(c) in used or a is c or a[5] != c[5]:
            continue
        fa = a[3] if a[4] == (x, y) else a[4]
        fc = c[3] if c[4] == (x, y) else c[4]
        if fa == (x, y) or fc == (x, y):
            continue
        if abs(math.remainder(ang(fa, (x, y)) - ang((x, y), fc), 2 * math.pi)) > 1e-4:
            continue
        a[3], a[4] = fa, fc
        del alive[id(c)]
        kill.append(c[0])
        used.update((id(a), id(c)))
        merged += 1
        changed = True
for r in alive.values():
    r[0].SetStart(pcbnew.VECTOR2I(*r[3]))
    r[0].SetEnd(pcbnew.VECTOR2I(*r[4]))
for o in kill:
    b.Remove(o)
b.Save(PCB)
print('removed %d idle vias on signal nets; merged %d collinear joints' % (len(kill) - merged, merged))
