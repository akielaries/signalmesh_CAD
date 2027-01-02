import collections
import json
import math
import os
import re
import sys

import pcbnew

# wnorm.py <in> <out> <bans.json> <changes.json>: one width per kind of signal track outside the bga courtyards
#   100 ohm pairs (DIFF100) 0.10, usb pairs (USB90) 0.11, other signals under 0.16 mm that are not 0.127 -> 0.127
# tracks touching the u100 / u21 / u11 courtyards, ddr, power and 0.2 / 0.25 mm tracks are left alone
# env WN_SKIP: regex on the short net name, those nets keep their widths
# a ban is an [x, y] point from a drc run; a track within WN_R mm of one (pairs 0.4) keeps its width
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
MM = 1e6
M = 0.2
boxes = []
for f in b.GetFootprints():
    if f.GetReference() in ('U100', 'U21', 'U11'):
        bb = f.GetCourtyard(f.GetLayer()).BBox()
        boxes.append((bb.GetLeft() / MM - M, bb.GetTop() / MM - M, bb.GetRight() / MM + M, bb.GetBottom() / MM + M))


def dseg(px, py, ax, ay, cx, cy):
    dx, dy = cx - ax, cy - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


SKIP = re.compile(os.environ['WN_SKIP']) if os.environ.get('WN_SKIP') else None
ch = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        continue
    cl = t.GetNetClassName()
    if SKIP and SKIP.search(t.GetNetname().split('/')[-1]):
        continue
    w = t.GetWidth()
    if 'PWR' in cl.split(',') and 'DIFF100' not in cl or cl == 'DDR':
        continue
    if 'DIFF100' in cl:
        tgt, r = 100000, 0.4
    elif 'USB90' in cl:
        tgt, r = 110000, 0.4
    elif w < 160000:
        tgt, r = 127000, float(os.environ.get('WN_R', '0.02'))
    else:
        continue
    if w == tgt:
        continue
    ax, ay, cx, cy = t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM
    if any(max(ax, cx) > l and min(ax, cx) < rr and max(ay, cy) > tp and min(ay, cy) < bt for l, tp, rr, bt in boxes):
        continue
    if any(dseg(x, y, ax, ay, cx, cy) < r for x, y in bans):
        continue
    ch.append([t.GetNetname().split('/')[-1], t.GetLayerName(), ax, ay, cx, cy, w / MM, tgt / MM, t.GetLength() / MM])
    t.SetWidth(tgt)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(ch, open(sys.argv[4], 'w'))
c = collections.Counter()
for r in ch:
    c[(r[6], r[7])] += r[8]
print('WNORM changed', len(ch), {k: round(v, 1) for k, v in c.items()})
