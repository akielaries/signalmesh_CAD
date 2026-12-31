import collections
import json
import re
import sys

# viaban.py <try.json> <ref.json> <moves.json> <bans.json>: ban moves that sit near a new violation
t, r, moves, bansf = sys.argv[1:5]
t = json.load(open(t)); r = json.load(open(r)); moves = json.load(open(moves)); bans = json.load(open(bansf))
strip = lambda s: re.sub(r', length [0-9.]+ mm', '', s)
key = lambda v: (v['type'], tuple(sorted(strip(i['description']) for i in v['items'])))
old = collections.Counter(key(v) for v in r['violations'])
bad = []
kinds = collections.Counter()
for v in t['violations']:
    k = key(v)
    if old[k] > 0:
        old[k] -= 1
        continue
    kinds[v['type']] += 1
    bad += [(i['pos']['x'], i['pos']['y']) for i in v['items']]
for v in t['unconnected_items']:
    bad += [(i['pos']['x'], i['pos']['y']) for i in v['items']]
n = 0
for m in moves:
    pts = [(m['old'][0] / 1e6, m['old'][1] / 1e6), (m['new'][0] / 1e6, m['new'][1] / 1e6)]
    if any(abs(x - px) < 1.3 and abs(y - py) < 1.3 for x, y in bad for px, py in pts):
        k = '%d,%d' % tuple(m['old'])
        bans[k] = bans.get(k, 0) + 1
        n += 1
json.dump(bans, open(bansf, 'w'))
print('new', dict(kinds), 'unconnected', len(t['unconnected_items']), 'banned', n, 'of', len(moves))
