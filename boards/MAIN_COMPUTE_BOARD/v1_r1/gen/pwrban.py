import collections
import json
import math
import re
import sys

# pwrban.py <try.json> <ref.json> <changes.json> <bans.json>: ban changes next to a new violation
t, r, chg, bansf = sys.argv[1:5]
t = json.load(open(t)); r = json.load(open(r)); chg = json.load(open(chg)); bans = set(json.load(open(bansf)))
strip = lambda s: re.sub(r', length [0-9.]+ mm', '', s)
key = lambda v: (v['type'], tuple(sorted(strip(i['description']) for i in v['items'])))
old = collections.Counter(key(v) for v in r['violations'])
bad = []; kinds = collections.Counter()
for v in t['violations']:
    k = key(v)
    if old[k] > 0:
        old[k] -= 1
        continue
    kinds[v['type']] += 1
    bad += [(i['pos']['x'], i['pos']['y'], None) for i in v['items']]
for v in t['unconnected_items']:
    for i in v['items']:
        m = re.search(r'\[(.*?)\]', i['description'])
        bad.append((i['pos']['x'], i['pos']['y'], m.group(1).split('/')[-1] if m else None))


def dps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    u = 0 if d2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / d2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)


unets = {n for x, y, n in bad if n}
n = 0
for c in chg:
    s = [q / 1e6 for q in c['seg']]
    if any(dps(x, y, *s) < 1.0 for x, y, _ in bad) or (c['what'] == 'rm' and c['net'] in unets):
        bans.add(c['k']); n += 1
json.dump(sorted(bans), open(bansf, 'w'))
print('new', dict(kinds), 'unconnected', len(t['unconnected_items']), 'banned', n, 'of', len(chg))
