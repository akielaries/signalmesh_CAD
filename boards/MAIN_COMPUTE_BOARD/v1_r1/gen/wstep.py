import collections
import json
import math
import re
import sys

# wstep.py <try.json> <ref.json> <changes.json> <levels.json>: step down every run next to a new violation
t, r, chg, lvf = sys.argv[1:5]
t = json.load(open(t)); r = json.load(open(r)); chg = json.load(open(chg)); lv = json.load(open(lvf))
strip = lambda s: re.sub(r', length [0-9.]+ mm', '', s)
key = lambda v: (v['type'], tuple(sorted(strip(i['description']) for i in v['items'])))
old = collections.Counter(key(v) for v in r['violations'])
bad = []
for v in t['violations']:
    k = key(v)
    if old[k] > 0:
        old[k] -= 1
        continue
    bad += [(i['pos']['x'], i['pos']['y']) for i in v['items']]
for v in t['unconnected_items']:
    bad += [(i['pos']['x'], i['pos']['y']) for i in v['items']]


def dps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    u = 0 if d2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / d2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)


hit = set()
for c in chg:
    s = [q / 1e6 for q in c['seg']]
    if any(dps(x, y, *s) < 0.8 for x, y in bad):
        hit.add(c['k'])
for k in hit:
    lv[k] = lv.get(k, 0) + 1
json.dump(lv, open(lvf, 'w'))
print('new violation points', len(bad), 'runs stepped', len(hit))
