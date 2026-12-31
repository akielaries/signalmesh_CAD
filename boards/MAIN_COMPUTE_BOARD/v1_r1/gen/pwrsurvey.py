import collections
import re
import sys

import pcbnew

# pwrsurvey.py <board>: per power net track stats, zones, tracks buried in own-net fill
b = pcbnew.LoadBoard(sys.argv[1])
def cls(t):
    return t.GetNetClassName()
st = collections.defaultdict(lambda: {'len': 0.0, 'n': 0, 'w': collections.Counter(), 'lay': collections.Counter(), 'vias': 0, 'buried': 0.0, 'buriedn': 0})
zones = collections.defaultdict(list)
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    for l in z.GetLayerSet().CuStack():
        zones[z.GetNetname()].append((z, l))
pw = re.compile(r'^(GND|AGND|\+|V[A-Z0-9_]*$|VREF|VTT|VCAP|VDD|VBUS)')
for t in b.GetTracks():
    n = t.GetNetname()
    s = n.split('/')[-1]
    c = cls(t)
    if not (pw.match(s) or 'PWR' in c.upper() or 'POWER' in n):
        continue
    d = st[n]
    d['cls'] = c
    if t.Type() == pcbnew.PCB_VIA_T:
        d['vias'] += 1
        continue
    L = t.GetLength() / 1e6
    d['len'] += L; d['n'] += 1; d['w'][round(t.GetWidth() / 1e6, 2)] += L; d['lay'][b.GetLayerName(t.GetLayer())[:3]] += L
    a, e = t.GetStart(), t.GetEnd()
    m = pcbnew.VECTOR2I((a.x + e.x) // 2, (a.y + e.y) // 2)
    for z, l in zones.get(n, ()):
        if l == t.GetLayer() and all(z.GetFilledPolysList(l).Contains(p, -1, t.GetWidth() // 2) for p in (a, e, m)):
            d['buried'] += L; d['buriedn'] += 1
            break
for n, d in sorted(st.items(), key=lambda x: -x[1]['len']):
    zl = sorted({b.GetLayerName(l)[:3] for z, l in zones.get(n, ())})
    print('%-22s %-5s len %7.1f n %4d vias %3d buried %6.1f/%3d w %s lay %s zones %s' % (n.split('/')[-1][:22], d.get('cls', '')[:5], d['len'], d['n'], d['vias'], d['buried'], d['buriedn'], {k: round(v) for k, v in sorted(d['w'].items())}, {k: round(v) for k, v in d['lay'].items()}, ','.join(zl)))
