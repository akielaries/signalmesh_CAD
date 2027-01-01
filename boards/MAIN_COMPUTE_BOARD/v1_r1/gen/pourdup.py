import collections
import json
import math
import os
import sys

import pcbnew

# pourdup.py <in> <out> <multi.json> <bans.json> <changes.json>: remove track groups that only join vias which
# a pour of the same net already joins (the short power "patches" between vias)
# a group goes only when it touches no pad and every via it touches sits in that pour; the caller must
# run the real drc afterwards (pcbnew's own connectivity count is not reliable here) and ban what opens
# env POURDUP_KEEP: dumpk rows that must stay, POURDUP_MAX: longest group in mm, POURDUP_BOX: x0,y0,x1,y1 only groups inside
SRC, DST, MJ, BJ, CH = sys.argv[1:6]
found = json.load(open(MJ))
bans = json.load(open(BJ)) if os.path.exists(BJ) else []
b = pcbnew.LoadBoard(SRC)
MM = 1e6
sh = lambda n: n.split('/')[-1]
KEEP = collections.defaultdict(list)
if os.environ.get('POURDUP_KEEP'):
    for k in json.load(open(os.environ['POURDUP_KEEP'])):
        if k[0] == 'PCB_TRACK':
            KEEP[b.GetLayerName(k[2])].append(((k[3] + k[5]) / 2, (k[4] + k[6]) / 2))
tr = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
key = lambda t: (sh(t.GetNetname()), t.GetLayerName(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
bykey = {key(t): t for t in tr}
vias = collections.defaultdict(list)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[sh(t.GetNetname())].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu) / 2))
pads = collections.defaultdict(list)
for p in b.GetPads():
    bb = p.GetBoundingBox()
    lays = [b.GetLayerName(l) for l in p.GetLayerSet().CuStack()]
    pads[sh(p.GetNetname())].append((p.GetPosition().x, p.GetPosition().y, max(bb.GetWidth(), bb.GetHeight()) / 2, lays, p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))


def dps(px, py, s):
    dx, dy = s[2] - s[0], s[3] - s[1]
    d2 = dx * dx + dy * dy
    u = 0 if d2 == 0 else max(0, min(1, ((px - s[0]) * dx + (py - s[1]) * dy) / d2))
    return math.hypot(px - s[0] - u * dx, py - s[1] - u * dy)


# group the found pairs by their track set and collect the nodes known to sit in the pour
grp = {}
for f in found:
    if len(f['tracks']) != 1 or not f['pour']:
        continue
    l = next(iter(f['tracks']))
    if l in f['pour'] or f['tracks'][l] > float(os.environ.get('POURDUP_MAX', '8')):
        continue
    k = (f['net'], l, frozenset(tuple(s[:4]) for s in f['segs'][l]))
    g = grp.setdefault(k, {'nodes': set(), 'segs': f['segs'][l], 'len': f['tracks'][l]})
    g['nodes'].add((f['a'][0], f['a'][1]))
    g['nodes'].add((f['b'][0], f['b'][1]))
BOX = [float(v) for v in os.environ['POURDUP_BOX'].split(',')] if os.environ.get('POURDUP_BOX') else None
out = []
why = collections.Counter()
rm = []
for (net, l, _), g in sorted(grp.items(), key=lambda kv: kv[1]['len']):
    segs = g['segs']
    if BOX and not all(BOX[0] < x < BOX[2] and BOX[1] < y < BOX[3] for x, y in g['nodes']):
        continue
    if any(math.hypot(x - bx, y - by) < 1.5 for x, y in g['nodes'] for bx, by in bans):
        why['banned'] += 1
        continue
    if any(math.hypot((s[0] + s[2]) / 2 - kx, (s[1] + s[3]) / 2 - ky) < 50000 for s in segs for kx, ky in KEEP[l]):
        why['owner copper'] += 1
        continue
    # smd pads touched: the track is a pad connection, not a patch
    if any(l in pl and not pth and dps(px, py, s) < r + s[4] / 2 for px, py, r, pl, pth in pads[net] for s in segs):
        why['touches smd pad'] += 1
        continue
    tv = {(round(x / MM, 3), round(y / MM, 3)) for x, y, r in vias[net] if any(dps(x, y, s) < r for s in segs)}
    tp = {(round(px / MM, 3), round(py / MM, 3)) for px, py, r, pl, pth in pads[net] if pth and any(dps(px, py, s) < r for s in segs)}
    if not (tv | tp) <= g['nodes']:
        why['a via outside the pour'] += 1
        continue
    ts = [bykey.get((net, l, s[0], s[1], s[2], s[3])) for s in segs]
    if any(t is None for t in ts):
        why['track not found'] += 1
        continue
    rm += ts
    out.append([net, l, sorted(g['nodes']), g['len'], len(ts)])
for t in {id(t): t for t in rm}.values():
    b.Remove(t)
json.dump(out, open(CH, 'w'))
print('POURDUP groups removed', len(out), collections.Counter(o[0] for o in out).most_common(), 'left', dict(why))
pcbnew.SaveBoard(DST, b)
