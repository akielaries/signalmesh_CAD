import sys, math, collections, re, pcbnew
# ugly.py board: count sharp corners (track doubling back at 45 degrees or less), right-angle corners and
# very short segments per signal net
b = pcbnew.LoadBoard(sys.argv[1]); POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP)')
at = collections.defaultdict(list); short = collections.Counter()
for t in b.GetTracks():
    if t.GetClass() != 'PCB_TRACK': continue
    n = t.GetNetname().split('/')[-1]
    if POWER.search(n): continue
    s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)
    if s == e: continue
    if t.GetLength() < 100000: short[n] += 1
    at[(n, t.GetLayer(), s)].append(e); at[(n, t.GetLayer(), e)].append(s)
acute = collections.Counter(); right = collections.Counter(); where = collections.defaultdict(list)
for (n, ly, p), others in at.items():
    if len(others) != 2: continue
    a, c = others; v1 = (a[0] - p[0], a[1] - p[1]); v2 = (c[0] - p[0], c[1] - p[1])
    if min(math.hypot(*v1), math.hypot(*v2)) < 150000: continue
    ang = abs(math.degrees(math.atan2(v1[0] * v2[1] - v1[1] * v2[0], v1[0] * v2[0] + v1[1] * v2[1])))
    if ang < 80: acute[n] += 1; where[n].append((b.GetLayerName(ly)[:3], round(p[0] / 1e6, 1), round(p[1] / 1e6, 1)))
    elif ang < 100: right[n] += 1
print('acute corners', sum(acute.values()), acute.most_common(15))
print('right-angle corners', sum(right.values()), right.most_common(10))
print('segments under 0.1 mm', sum(short.values()), short.most_common(10))
print({n: where[n][:3] for n, _ in acute.most_common(6)})
