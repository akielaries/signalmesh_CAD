import collections
import json
import os
import re
import sys

import pcbnew

# thin.py <in> <out> <bans.json> <changes.json>: signal tracks narrower than 0.127 mm that lie wholly outside
# the bga courtyards (u100, u21, u11) and the *_ESC rule areas are set to 0.127; pairs, ddr and power are skipped
# env THIN_SKIP: comma list of nets whose class wants the narrow width (GTP_RREF is in DIFF100)
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
MM = 1e6
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+'), ('H', 'L'), ('L', 'H')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


boxes = []
for f in b.GetFootprints():
    if f.GetReference() in ('U100', 'U21', 'U11'):
        bb = f.GetCourtyard(f.GetLayer()).BBox()
        boxes.append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
# env THIN_ESC=1: also widen inside the *_ESC rule areas (still not inside the bga courtyards)
for z in b.Zones():
    if not os.environ.get('THIN_ESC') and z.GetIsRuleArea() and z.GetZoneName().endswith('_ESC'):
        bb = z.GetBoundingBox()
        boxes.append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
M = 0.15


def touches(ax, ay, bx, by):
    for l, t, r, bt in boxes:
        if max(ax, bx) > l - M and min(ax, bx) < r + M and max(ay, by) > t - M and min(ay, by) < bt + M:
            return True
    return False


ch = []
for t in b.GetTracks():
    if t.GetClass() != 'PCB_TRACK' or t.GetWidth() >= 127000:
        continue
    n = sh(t.GetNetname())
    if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or n in os.environ.get('THIN_SKIP', '').split(','):
        continue
    ax, ay, bx, by = t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM
    if touches(ax, ay, bx, by):
        continue
    BR = float(os.environ.get('THIN_BAN_R', '1.0'))
    if any(abs((ax + bx) / 2 - x) < BR and abs((ay + by) / 2 - y) < BR for x, y in bans) or \
            any(min(abs(ax - x) + abs(ay - y), abs(bx - x) + abs(by - y)) < 0.01 for x, y in bans):
        continue
    ch.append([n, t.GetLayerName(), ax, ay, bx, by, t.GetWidth() / MM, t.GetLength() / MM])
    t.SetWidth(127000)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(ch, open(sys.argv[4], 'w'))
print('THIN widened', len(ch), 'length mm', round(sum(c[7] for c in ch), 1), collections.Counter(c[0] for c in ch).most_common(12))
