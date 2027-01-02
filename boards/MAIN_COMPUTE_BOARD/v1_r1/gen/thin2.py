import collections
import json
import math
import os
import re
import sys

import pcbnew

# thin2.py <in> <out> <bans.json> <changes.json>: like thin.py but works up to the bga courtyards
# a signal track narrower than 0.127 mm is split where it leaves a courtyard (u100, u21, u11, plus T2_M mm) and the
# part outside is set to 0.127 when it is at least T2_MIN mm long. pairs, ddr, power and THIN_SKIP nets are skipped
# a ban is an [x, y] point; a piece whose ends or middle lie within 0.02 mm of one keeps its width
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
MM = 1e6
MARG = float(os.environ.get('T2_M', '0.2'))
MINL = float(os.environ.get('T2_MIN', '0.6'))
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}
skip = set(os.environ.get('THIN_SKIP', '').split(','))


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
        boxes.append((bb.GetLeft() / MM - MARG, bb.GetTop() / MM - MARG, bb.GetRight() / MM + MARG, bb.GetBottom() / MM + MARG))


def inside_spans(a, c):
    # parameter intervals of a -> c inside any box
    out = []
    dx, dy = c[0] - a[0], c[1] - a[1]
    for l, t, r, bt in boxes:
        t0, t1 = 0.0, 1.0
        ok = True
        for p, d, lo, hi in ((a[0], dx, l, r), (a[1], dy, t, bt)):
            if abs(d) < 1e-12:
                if p < lo or p > hi:
                    ok = False
                continue
            u0, u1 = (lo - p) / d, (hi - p) / d
            if u0 > u1:
                u0, u1 = u1, u0
            t0, t1 = max(t0, u0), min(t1, u1)
        if ok and t0 < t1:
            out.append((t0, t1))
    return sorted(out)


banned = lambda x, y: any(abs(x - bx) < 0.02 and abs(y - by) < 0.02 for bx, by in bans)
TR = [(t, sh(t.GetNetname()), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth(), t.GetLayer(), t.GetNet())
      for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetWidth() < 127000 and t.GetLength() > 0]
ch, add, kill = [], [], []
for t, n, a, c, w, ly, net in TR:
    if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or n in skip:
        continue
    A, C = (a[0] / MM, a[1] / MM), (c[0] / MM, c[1] / MM)
    L = math.hypot(C[0] - A[0], C[1] - A[1])
    spans = inside_spans(A, C)
    # free intervals
    free, pos = [], 0.0
    for s0, s1 in spans:
        if s0 > pos:
            free.append((pos, s0))
        pos = max(pos, s1)
    if pos < 1.0:
        free.append((pos, 1.0))
    free = [(f0, f1) for f0, f1 in free if (f1 - f0) * L >= MINL or (f0 == 0.0 and f1 == 1.0)]
    if not free:
        continue

    def pt(u):
        if u <= 0.0:
            return a
        if u >= 1.0:
            return c
        # keep the point on the 0/45/90 line after rounding to 1 um
        d = round(u * L * 1000) / 1000 / L
        return (int(round(a[0] + (c[0] - a[0]) * d)), int(round(a[1] + (c[1] - a[1]) * d)))
    cuts = sorted({0.0, 1.0} | {u for f in free for u in f})
    pieces = []
    for u0, u1 in zip(cuts, cuts[1:]):
        p0, p1 = pt(u0), pt(u1)
        if p0 == p1:
            continue
        wide = any(f0 <= u0 and u1 <= f1 for f0, f1 in free)
        mx, my = (p0[0] + p1[0]) / 2 / MM, (p0[1] + p1[1]) / 2 / MM
        if wide and (banned(mx, my) or banned(p0[0] / MM, p0[1] / MM) or banned(p1[0] / MM, p1[1] / MM)):
            wide = False
        pieces.append((p0, p1, 127000 if wide else w))
    if not any(p[2] != w for p in pieces):
        continue
    kill.append(t)
    for p0, p1, pw in pieces:
        add.append((p0, p1, pw, ly, net))
        if pw != w:
            ch.append([n, b.GetLayerName(ly), p0[0] / MM, p0[1] / MM, p1[0] / MM, p1[1] / MM, w / MM, math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / MM])
for p0, p1, pw, ly, net in add:
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pcbnew.VECTOR2I(*p0))
    s.SetEnd(pcbnew.VECTOR2I(*p1))
    s.SetWidth(pw)
    s.SetLayer(ly)
    s.SetNet(net)
    b.Add(s)
for t in kill:
    b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(ch, open(sys.argv[4], 'w'))
print('THIN2 widened pieces', len(ch), 'length mm', round(sum(c[7] for c in ch), 1), 'tracks split or changed', len(kill))
