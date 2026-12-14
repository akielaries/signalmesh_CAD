import atexit
import collections
import heapq
import json
import os
import random
import re
import subprocess
import sys

import numpy as np
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# audio v2 panel from the netlist: two 160 x 100 mm cards, one above the other, on a
# snap-apart panel. each card is placed in card-local coordinates: front edge at x = 0, backplane connector on
# the rear edge at x = 160, y down; xf() turns that into panel coordinates
# the master card is placed only (clusters in rows). the fx card is laid out in tiles with scripted copper
# inside the tiles, supply spines on the back and the left / right channels as identical copies
# usage: pcb.py <out.net> <board.kicad_pcb> [placement.png]
NET, PCB = sys.argv[1:3]
PNG = sys.argv[3] if len(sys.argv) > 3 else None
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
FPDIR = '/usr/share/kicad/footprints/'
LIBDIR = {'my_footprints': '/home/akiel/trunk/pub/my_footprints',
          'AUDIO_BOARD': os.path.join(HERE, '..', 'AUDIO_BOARD.pretty')}
CARDW, CARDH, GAP, O = 160.0, 100.0, 1.0, 10.0
# card -> row on the panel
CARDS = {'MASTER': 0, 'FX': 1}
PFX = {'MASTER': '', 'FX': 'FX_'}
GRID = 0.5
ROW = 2.5              # row pitch of the passives around an ic
ROW06 = 3.0            # the same for clusters of 0603 parts
TIGHT = 4.0            # cost per mm of cluster outline growth on a dense card
SPACE = 0.5            # minimum gap between courtyards (and reference texts)
TXT = 0.8
CHAR = 0.9 * TXT       # advance per character of the reference text
TOFF = {}              # ref -> sideways shift of its reference text
HIDE = set()           # parts placed without room for their reference (dense cards)
ROWD = 1.5             # row pitch on a dense card
EXTRA = {}             # ref -> label printed after its reference
# outline, connector and holes as on the compute card, so the cards stack on standoffs
A1 = (CARDW - 12.33, 10.67)             # backplane connector pin a1
HOLES = ((17.52, 7.02), (137.83, 7.02), (11.02, 93.53), (137.83, 93.33))
SUPPLY_X = 140.5                        # right edge of the supply column, just ahead of the connector
# what sits where on each card. parts are (x, y, rot); labels (text, x, y, size, angle)
# master: jacks on the front edge, opening outward, then the panel ffcs; the U.FL stand in a column behind
# the jacks and the drive control ffc is on the top edge
# fx: U.FL and both control ffcs on the front edge
JACKS = {'J4': (11.5, 27.0, 180, 'LINE L', 11.6), 'J5': (11.5, 46.0, 180, 'LINE R', 30.7),
         'J6': (6.0, 62.0, 0, 'PHONES', 49.7)}
FFCS = {'J7': (5.0, 71.0, 270), 'J8': (5.0, 83.0, 270), 'J119': (30.0, 5.0, 180),
        'J125': (5.0, 40.0, 270), 'J126': (5.0, 60.0, 270)}
UFL_AT = {'MASTER': lambda k: (30.0, 16.0 + 6.0 * k, 180), 'FX': lambda k: (4.0, (15.0, 25.0, 75.0, 85.0)[k], 180)}
X0 = {'MASTER': 44.5, 'FX': 11.5}       # where the room for the circuit starts
Y0, Y1 = 11.5, 89.0                     # rows stay between the mounting holes
NAME_AT = {'MASTER': (30.0, 94.0), 'FX': (5.0, 5.0)}

nets, comps = netlist(NET)
txt = open(NET).read()
info = {}
HINT = {}              # cap -> the ic the schematic says it decouples
BACK = set()           # parts the schematic puts on the back of the board
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\n\t\t\)', txt, re.S):
    blk = m.group(2)
    sp = re.search(r'\(sheetpath\s*\(names "([^"]*)"\)\s*\(tstamps "([^"]*)"\)', blk)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)
    info[m.group(1)] = (sp.group(1).strip('/') if sp else '', (sp.group(2) if sp else '/') + ts[-1])
    if re.search(r'\(name "Place"\)\s*"back"', blk):
        BACK.add(m.group(1))
    dec = re.search(r'\(name "Decouples"\)\s*"([^"]+)"', blk)
    if dec:
        HINT[m.group(1)] = dec.group(1)
pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
card_of = {r: info[r][0] for r in comps}
num = lambda ref: int(re.sub(r'\D', '', ref))
natural = lambda ref: (re.sub(r'\d', '', ref), num(ref))


def xf(card, x, y, rot=0):
    # card-local -> panel
    return O + x, O + CARDS[card] * (CARDH + GAP) + y, rot % 360


def rotp(x, y, rot):
    # kicad footprint rotation, y down
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[rot % 360]


def snap(v):
    return round(round(v / GRID) * GRID, 3)


# pcbnew and kicad-cli rewrite the project file next to the board with their defaults: put back the one
# that is there, also when this script stops early
PRO = os.path.splitext(PCB)[0] + '.kicad_pro'
pro = open(PRO, 'rb').read() if os.path.exists(PRO) else None
if pro is not None:
    atexit.register(lambda: open(PRO, 'wb').write(pro))
b = pcbnew.NewBoard(PCB)
b.SetCopperLayerCount(4)
netobj = {}


def net(n):
    if n not in netobj:
        netobj[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(netobj[n])
    return netobj[n]


# footprints, with their courtyard box and pads at rotation 0
fps, geo = {}, {}
for ref, (val, fpid) in comps.items():
    lib, name = fpid.split(':', 1)
    f = pcbnew.FootprintLoad(LIBDIR.get(lib, FPDIR + lib + '.pretty'), name)
    f.SetReference(ref)
    f.SetValue(val)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(info[ref][1]))
    f.SetPosition(V(0, 0))
    b.Add(f)
    if ref in BACK:
        # flipping needs the footprint to be on a board
        f.Flip(V(0, 0), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(0)
    xs, ys = [], []
    for g in f.GraphicalItems():
        if g.GetLayer() == (pcbnew.B_CrtYd if ref in BACK else pcbnew.F_CrtYd):
            r = g.GetBoundingBox()
            xs += [r.GetLeft() / MM, r.GetRight() / MM]
            ys += [r.GetTop() / MM, r.GetBottom() / MM]
    pads = []
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n:
            p.SetNet(net(n))
        pads.append((p.GetNumber(), p.GetPosition().x / MM, p.GetPosition().y / MM, n))
    # plated and unplated holes come through to the back: (x, y, radius of the pad or hole)
    tht = [(p.GetPosition().x / MM, p.GetPosition().y / MM, max(p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y, p.GetDrillSize().x) / 2 / MM)
           for p in f.Pads() if p.GetDrillSize().x > 0]
    geo[ref] = dict(crt=(min(xs), min(ys), max(xs), max(ys)), pads=pads, tht=tht)
    fps[ref] = f


def court(ref, x, y, rot):
    x0, y0, x1, y1 = geo[ref]['crt']
    pts = [rotp(px, py, rot) for px in (x0, x1) for py in (y0, y1)]
    return (x + min(p[0] for p in pts), y + min(p[1] for p in pts),
            x + max(p[0] for p in pts), y + max(p[1] for p in pts))


def label_at(ref, x, y, rot):
    # reference text sits above the courtyard, centred unless shifted
    return x + TOFF.get(ref, 0.0), court(ref, x, y, rot)[1] - 0.7


def textw(ref):
    if ref in HIDE:
        return 0.0
    s = ref + (' ' + EXTRA[ref] if ref in EXTRA else '')
    return CHAR * len(s) + 0.2


def keep(ref, x, y, rot, off=0.0):
    # (courtyard, courtyard plus the reference text above it)
    c = court(ref, x, y, rot)
    if ref in HIDE:
        return c, c
    w = textw(ref)
    return c, (min(c[0], x + off - w / 2), c[1] - 1.1, max(c[2], x + off + w / 2), c[3])


def outward(ref, x, y, rot):
    # text shift for a decoupling cap: a reference wider than the part grows away from the ic (at x = 0),
    # so it does not push the cap off its pin
    c = court(ref, x, y, rot)
    return max(0.0, textw(ref) - (c[2] - c[0])) / 2 * (1 if x >= 0 else -1)


def hit(a, z):
    # courtyards closer than SPACE, or a text on top of anything
    def near_(p, q, gap):
        return p[0] < q[2] + gap - 1e-6 and q[0] < p[2] + gap - 1e-6 and p[1] < q[3] + gap - 1e-6 and q[1] < p[3] + gap - 1e-6
    return near_(a[0], z[0], SPACE) or near_(a[1], z[1], 0.1)


def pads_at(ref, x, y, rot):
    return [(n, x + rotp(px, py, rot)[0], y + rotp(px, py, rot)[1]) for _, px, py, n in geo[ref]['pads'] if n]


def near(ref, targets, rects, free=False, pitch=ROW, tight=False, ax=0.0, box=None, mate=None):
    # best free spot for ref: its pads as close as possible to the target pads on the same nets
    # passives sit in rows (ROW pitch about the ic), decoupling caps (free) anywhere on the grid
    # ax: x of the ic the part belongs to. box: (x0, y0, x1, y1) the part has to stay inside
    # mate: (part, axis x) another part that goes down at the same time as the mirror image about the axis
    tn = collections.defaultdict(list)
    for n, tx, ty in targets:
        tn[n].append((tx, ty))
    cx = snap(sum(t[1] for t in targets) / len(targets)) if targets else 0.0
    cy = snap(sum(t[2] for t in targets) / len(targets)) if targets else 0.0
    step = GRID if free else pitch
    y0 = cy if free else round(cy / pitch) * pitch
    best = None
    two = len(geo[ref]['pads']) == 2
    # tight: also charge for every millimetre the cluster's outline grows
    bx0, by0 = min(r[1][0] for r in rects), min(r[1][1] for r in rects)
    bx1, by1 = max(r[1][2] for r in rects), max(r[1][3] for r in rects)
    rects = [r for r in rects if r[1][2] > cx - 27 and r[1][0] < cx + 27 and r[1][3] > cy - 27 and r[1][1] < cy + 27]
    for rot in ((0, 180) if two or not free else (0,)):
        for j in range(-14, 15):
            y = round(y0 + j * step, 3)
            if abs(y - cy) > 20:
                continue
            for i in range(-40, 41):
                x = round(cx + i * GRID, 3)
                cost = 0.002 * (abs(x) + abs(y))
                for n, px, py in pads_at(ref, x, y, rot):
                    if n in tn:
                        cost += min(abs(px - tx) + abs(py - ty) for tx, ty in tn[n])
                if not targets:
                    cost += abs(x) + abs(y)
                if best and cost >= best[0]:
                    continue
                k = keep(ref, x, y, rot, outward(ref, x - ax, y, rot) if free else 0.0)
                if box and (k[0][0] < box[0] or k[1][1] < box[1] or k[0][2] > box[2] or k[1][3] > box[3]):
                    continue
                if tight and not free:
                    cost += TIGHT * (max(0.0, bx0 - k[1][0]) + max(0.0, k[1][2] - bx1)
                                   + max(0.0, by0 - k[1][1]) + max(0.0, k[1][3] - by1))
                    if best and cost >= best[0]:
                        continue
                if any(hit(k, r) for r in rects):
                    continue
                if mate:
                    km = keep(mate[0], 2 * mate[1] - x, y, rot)
                    if hit(k, km) or any(hit(km, r) for r in rects) or (
                            box and (km[0][0] < box[0] or km[1][1] < box[1] or km[0][2] > box[2] or km[1][3] > box[3])):
                        continue
                best = (cost, x, y, rot)
    if not best:
        raise OverflowError('no room near its pins for ' + ref)
    return best[1:]


def cluster(anchor, decaps, sats, sig, rot=0, pitch=ROW, tight=False, at=(0.0, 0.0), world=None, box=None,
            mates=None, axis=0.0):
    # anchor ic at the origin; its decoupling caps go down first, right at their supply pins, then the
    # passives in order of how directly they connect to it
    # with world (the keep-outs of everything already on the card, the ic at `at` among them) the parts go
    # straight onto the card, sharing the room with their neighbours, and card positions come back
    # mates: part -> the other channel's part, which is put down with it as its mirror image about axis
    pos = {anchor: (at[0], at[1], rot)}
    rects = world if world is not None else [keep(anchor, 0.0, 0.0, rot)]

    def put(ref, targets, free=False):
        q = (mates or {}).get(ref)
        pos[ref] = near(ref, targets, rects, free, pitch, tight, at[0], box, (q, axis) if q else None)
        if free:
            TOFF[ref] = outward(ref, pos[ref][0] - at[0], *pos[ref][1:])
        rects.append(keep(ref, *pos[ref], TOFF.get(ref, 0.0)))
        if q:
            # the mate is turned so that its pads mirror this part's, where the footprint allows it
            x, y, r0 = pos[ref]
            want = sorted((round(2 * axis - px, 2), round(py, 2), NETMAP.get(n, n)) for n, px, py in pads_at(ref, x, y, r0))
            turn = [t for t in (r0, (r0 + 180) % 360)
                    if sorted((round(px, 2), round(py, 2), n) for n, px, py in pads_at(q, 2 * axis - x, y, t)) == want]
            pos[q] = (2 * axis - x, y, turn[0] if turn else r0)
            rects.append(keep(q, *pos[q]))

    def placed_pads(want):
        return [(n, x, y) for r in pos for n, x, y in pads_at(r, *pos[r]) if n in want]

    late = []
    for cap, rail in sorted(decaps, key=lambda q: geo[q[0]]['crt'][2]):
        t = [q for q in pads_at(anchor, at[0], at[1], rot) if q[0] == rail]
        if t:
            put(cap, t, free=True)
        else:
            late.append((cap, rail))
    todo = list(sats)
    while todo:
        ready = [(r, placed_pads(sig[r])) for r in todo]
        ready = [(r, t) for r, t in ready if t]
        if not ready:
            for r in todo:
                put(r, [])
            break
        # most connections first, then top to bottom
        ready.sort(key=lambda q: (-len(q[1]), min(t[2] for t in q[1]), min(t[1] for t in q[1]), natural(q[0])))
        r, t = ready[0]
        put(r, t)
        todo.remove(r)
    for cap, rail in late:
        put(cap, placed_pads({rail}), free=True)
    if world is not None:
        return dict(pos=pos)
    x0, y0 = min(r[1][0] for r in rects), min(r[1][1] for r in rects)
    x1, y1 = max(r[1][2] for r in rects), max(r[1][3] for r in rects)
    ox, oy = snap(x0) - (GRID if snap(x0) > x0 else 0), snap(y0) - (GRID if snap(y0) > y0 else 0)
    return dict(pos={r: (x - ox, y - oy, rot) for r, (x, y, rot) in pos.items()}, w=x1 - ox, h=y1 - oy, anchor=anchor)


# ---- tiled layout (level 3) ----
# every ic with its parts is a tile, 13.5 mm high. a tile that exists once per channel is laid out once and
# its twin gets the same part positions, so left and right copper can be identical. tiles stand in rows:
# three lanes of two rows each, the left channel in the top lane, the right channel in the bottom lane (the
# same layout moved down by LANE), shared tiles in the middle lane and after the channel tiles
TILE_H = 13.5
CHANNEL = 3.5          # strip between the two rows of a lane: the supply taps and, on the back, the spines
LANE = 32.0            # lane pitch
LANE_Y = 2.5           # top of the first lane
# per card: where the rows of the outer lanes start (upper row, lower row), clear of what is at the front;
# the order the shared tiles are dealt out in (-1 last stage first, 1 first stage first); and whether a
# two-channel ic gets its two channels' parts as mirror images left and right of it
GEOM = {'FX': dict(start=(21.5, 15.0), order=-1, mirror=False),
        'MASTER': dict(start=(44.5, 44.5), order=1, mirror=True)}
TILE_END = 133.5       # rows level with a rear mounting hole end ahead of it
TILE_GAP = 0.5
TILES = collections.defaultdict(list)   # card -> tiles as dicts (anchor, type, box, lane, row, kind)
TYPE = {}              # anchor -> the anchor its tile type is named after (the left twin)
MIRRORED = {}          # anchor -> pairs of parts set out as mirror images inside its tile
NETMAP = {}            # net -> the same net of the other channel
# pin swaps that turn a two-channel ic into itself with the channels exchanged
SWAPS = {'OPA1678': {'1': '7', '2': '6', '3': '5'},
         'LM13700': {'1': '16', '2': '15', '3': '14', '4': '13', '5': '12', '7': '10', '8': '9'},
         '4053': {'12': '2', '13': '1', '14': '15', '11': '10'}}


def other_channel(n):
    # the name of the other channel's net, going by the name alone
    head, tail = n.rsplit('/', 1) if '/' in n else ('', n)
    for a, z in (('_L_', '_R_'), ('_R_', '_L_')):
        if a in tail:
            return (head + '/' if head or n.startswith('/') else '') + tail.replace(a, z)
    for a, z in (('L', 'R'), ('R', 'L')):
        if tail.endswith(a):
            return (head + '/' if head or n.startswith('/') else '') + tail[:-1] + z
    return None


def pairing(refs, is_rail):
    # which part of the right channel does what each part of the left channel does. it starts from nets
    # whose names differ only in L / R and spreads over parts and unnamed nets: two parts of the same kind
    # pair up when their pins sit on paired nets and nothing else fits. a two-channel ic pairs with itself
    pm = collections.defaultdict(dict)
    for (r, p), n in pin_net.items():
        pm[r][p] = n
    netmap = {}
    for r in refs:
        for n in pm[r].values():
            o = other_channel(n)
            if is_rail(n):
                netmap[n] = n
            elif o and o in nets and o != n and n not in netmap and o not in netmap:
                netmap[n], netmap[o] = o, n
    match = {}

    def fits(p, q, perm):
        known = 0
        for pin, n in pm[p].items():
            n2 = pm[q].get(perm.get(pin, pin))
            if n2 is None or netmap.get(n, n2) != n2 or netmap.get(n2, n) != n:
                return 0
            known += n in netmap and not is_rail(n) and n != n2
        return known

    def perms(p, q):
        if p == q:
            s = SWAPS.get(comps[p][0].split()[0])
            if s:
                yield dict(s, **{v: k for k, v in s.items()})
            return
        yield {}
        if len(pm[p]) == 2:
            a, z = sorted(pm[p])
            yield {a: z, z: a}

    grew = True
    while grew:
        grew = False
        for p in refs:
            if p in match:
                continue
            found = []
            for q in refs:
                if q in match or comps[q] != comps[p]:
                    continue
                for perm in perms(p, q):
                    if fits(p, q, perm):
                        found.append((q, perm))
                        break
            if len(found) > 1 and all(pm[q] == pm[found[0][0]] for q, _ in found):
                # parts in parallel: the first with the first, and so on
                same = sorted((s for s in refs if s not in match and comps[s] == comps[p] and pm[s] == pm[p]),
                              key=natural)
                found = sorted(found, key=lambda f: natural(f[0]))[same.index(p):same.index(p) + 1]
            if len(found) == 1:
                q, perm = found[0]
                match[p], match[q] = q, p
                for pin, n in pm[p].items():
                    n2 = pm[q][perm.get(pin, pin)]
                    netmap[n], netmap[n2] = n2, n
                grew = True
    return match, netmap


def tiles(card, refs, anchors, loose, owner, decap, sig, on, d_of, supply, reg, pump, module, pos, is_rail):
    match, netmap = pairing(refs, is_rail)
    NETMAP.update(netmap)
    twin = {a: match[a] for a in anchors if match.get(a, a) != a}
    lefts = sorted((a for a in twin if natural(a) < natural(twin[a])), key=lambda a: (d_of(a), natural(a)))
    shared = [a for a in anchors if a not in twin]
    # a channel tile holds the same parts as its twin: the left tile decides, anything that has no twin
    # in the other tile goes to a shared tile it connects to
    stray = []
    for a in lefts:
        for r in loose:
            if owner[r] == a and r not in decap and match.get(r, r) != r:
                owner[match[r]] = twin[a]
    for a in lefts:
        for x, y in ((a, twin[a]), (twin[a], a)):
            for r in loose:
                if owner[r] == x and r not in decap and (match.get(r, r) == r or owner[match[r]] != y):
                    stray.append(r)
    for r in stray:
        score = collections.Counter(q if q in shared else owner[q] for n in sig[r] for q in on[n]
                                    if q in shared or (q in owner and owner[q] in shared and q not in stray))
        owner[r] = score.most_common(1)[0][0] if score else pump

    def build(a):
        mine = [r for r in loose if owner[r] == a]
        sats = [r for r in mine if r not in decap]
        two = [r for r in sats if len(geo[r]['pads']) == 2]
        big = sum(0.7 < geo[r]['crt'][3] < 0.8 for r in two) > len(two) / 2 or a in supply
        k = keep(a, 0.0, 0.0, 0)[1]
        mid = snap((k[1] + k[3]) / 2)
        box = None if a in module else (-200.0, mid - TILE_H / 2, 200.0, mid + TILE_H / 2)
        # a two-channel ic: the right channel's parts mirror the left channel's about the ic
        mates = {}
        if GEOM[card]['mirror'] and match.get(a) == a:
            for r in sorted(sats, key=natural):
                q = match.get(r, r)
                if q != r and q in sats and q not in mates and r not in mates.values():
                    mates[r] = q
        sats = [r for r in sats if r not in mates.values()]
        k0 = keep(a, 0.0, 0.0, 0)[0]
        c = cluster(a, [(r, decap[r]) for r in mine if r in decap], sats, sig, 0, 2.5 if big else 2.0, True, box=box,
                    mates=mates, axis=round((k0[0] + k0[2]) * 2) / 4)
        MIRRORED[a] = len(mates)
        c['top'] = mid - TILE_H / 2 + c['pos'][a][1] if box else 0.0
        return c

    cl = {}
    for a in lefts:
        z = twin[a]
        c = cl[a] = build(a)
        # the twin: same places; a two-pad part is turned if its pads are the other way round
        order = lambda x: sorted((r for r in loose if owner[r] == x and r in decap),
                                 key=lambda r: (decap[r], geo[r]['crt'][2], natural(r)))
        mate = dict(zip(order(a), order(z)))
        assert len(order(a)) == len(order(z)) and all(decap[r] == decap[q] for r, q in mate.items()), (a, z)
        p2 = {z: c['pos'][a]}
        for r, (x, y, rot) in c['pos'].items():
            if r == a:
                continue
            q = mate[r] if r in decap else match[r]
            want = sorted((round(px, 2), round(py, 2), netmap.get(n, n)) for n, px, py in pads_at(r, 0.0, 0.0, rot))
            turn = [t for t in (rot, (rot + 180) % 360)
                    if sorted((round(px, 2), round(py, 2), n) for n, px, py in pads_at(q, 0.0, 0.0, t)) == want]
            assert turn, (r, q)
            p2[q] = (x, y, turn[0])
            TOFF[q] = TOFF.get(r, 0.0)
        cl[z] = dict(c, pos=p2, anchor=z)
        TYPE[a] = TYPE[z] = a
    for a in shared:
        cl[a] = build(a)
        TYPE[a] = a

    def put(a, x, y, lane, row, kind):
        c = cl[a]
        for r, (px, py, rot) in c['pos'].items():
            pos[r] = (x + px, y - c['top'] + py, rot)
        TILES[card].append(dict(anchor=a, type=TYPE[a], box=(x, y, x + c['w'], y + TILE_H), lane=lane, row=row,
                                kind=kind, parts=sorted(c['pos'])))

    rowy = lambda lane, row: LANE_Y + lane * LANE + row * (TILE_H + CHANNEL)
    step = lambda x: snap(x + GRID - 0.001)
    # channel tiles in chain order over the two rows of their lane, split where the rows come out most even
    w = [cl[a]['w'] + TILE_GAP for a in lefts]
    k = min(range(len(lefts) + 1), key=lambda k: max(sum(w[:k]), sum(w[k:])))
    xe = list(GEOM[card]['start'])
    for row, part in enumerate((lefts[:k], lefts[k:])):
        x = GEOM[card]['start'][row]
        for a in part:
            put(a, x, rowy(0, row), 0, row, 'left')
            put(twin[a], x, rowy(2, row), 2, row, 'right')
            x = step(x + cl[a]['w'] + TILE_GAP)
        xe[row] = x
    # middle lane: reverb module at the front, supply at the rear
    strips = []
    xm, xs = X0[card], SUPPLY_X
    for a in module:
        c = cl[a]
        y = snap(LANE_Y + LANE + (2 * TILE_H + CHANNEL - c['h']) / 2)
        for r, (px, py, rot) in c['pos'].items():
            pos[r] = (xm + GRID + px, y + py, rot)
        TILES[card].append(dict(anchor=a, type=a, box=(xm + GRID, y, xm + GRID + c['w'], y + c['h']), lane=1, row=0,
                                kind='module', parts=sorted(c['pos'])))
        xm = step(xm + GRID + c['w'] + TILE_GAP)
    col = [reg, pump] + [a for a in supply if a not in (reg, pump)]
    left = SUPPLY_X
    edge = [SUPPLY_X, SUPPLY_X]
    for i, a in enumerate(col):
        # regulator in the upper row, the rest side by side in the lower row
        row = min(i, 1)
        x = snap(edge[row] - cl[a]['w']) - GRID
        put(a, x, rowy(1, row), 1, row, 'supply')
        edge[row] = x - TILE_GAP
        left = min(left, x)
    xs = left - TILE_GAP
    # shared tiles fill the middle lane from the module on, then the ends of the channel lanes: last stage
    # first; if they do not all fit that way the order is disturbed a little more each try
    todo = sorted((a for a in shared if a not in supply and a not in module),
                  key=lambda a: (GEOM[card]['order'] * d_of(a), natural(a)))
    rng = random.Random(1)
    for k in range(4000):
        key = {a: i + rng.uniform(0, k / 50.0) for i, a in enumerate(todo)}
        seq = sorted(todo, key=key.get)
        strips = [[1, 0, xm, xs], [1, 1, xm, xs], [0, 0, xe[0], TILE_END], [2, 0, xe[0], SUPPLY_X],
                  [0, 1, xe[1], SUPPLY_X], [2, 1, xe[1], TILE_END]]
        if not lefts:
            # no channel tiles: the chain runs down the card, lane by lane
            strips = [strips[i] for i in (2, 4, 0, 1, 3, 5)]
        spot = {}
        for a in seq:
            for s in strips:
                if s[2] + cl[a]['w'] <= s[3]:
                    spot[a] = (s[2], s[0], s[1])
                    s[2] = step(s[2] + cl[a]['w'] + TILE_GAP)
                    break
        if len(spot) == len(todo):
            break
    else:
        raise OverflowError('%s: the rows have no room for tiles %s; widths %s; rows left %s'
                            % (card, [a for a in todo if a not in spot], {q: round(cl[q]['w'], 1) for q in cl},
                               [(s[0], s[1], round(s[3] - s[2], 1)) for s in strips]))
    for a in todo:
        put(a, spot[a][0], rowy(*spot[a][1:]), spot[a][1], spot[a][2], 'shared')
    print('%s tiles: %d channel types x 2 (%s), %d shared, %d stray parts moved to shared tiles (%s); mirrored '
          'pairs inside two-channel tiles: %s'
          % (card, len(lefts), ' '.join('%s/%s' % (a, twin[a]) for a in lefts), len(shared), len(stray), ' '.join(stray),
             {a: n for a, n in MIRRORED.items() if n and card_of[a] == card}))
    rows = [[t['anchor'] for t in TILES[card] if (t['lane'], t['row']) == lr] for lr in
            ((0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1))]
    return cl, rows, col


def plan(card, level=0):
    # level 3: tiles (see above). level 0: clusters in rows. 1, for a card that does not fit in rows: clusters packed for area, each put
    # at the first free spot in flow order. 2: as 1, and the passives lose their references to save room
    dense = level > 0
    # returns {ref: (x, y, rot)} in card-local coordinates, the cluster of each part and the labels
    refs = sorted((r for r in comps if card_of[r] == card), key=natural)
    p = PFX[card]
    g, v5, n5, vd = p + 'GND', p + '+5V', p + '-5V', p + '+5VD'
    is_rail = lambda n: n.split('/')[-1] in (g, v5, n5, vd) and '/' not in n.strip('/')
    val = lambda r: comps[r][0]
    pos, labels = {}, []
    # fixed parts: connectors and holes
    refat = {}
    ufl = sorted((r for r in refs if 'U.FL' in comps[r][1]), key=natural)
    for r in refs:
        fp = comps[r][1]
        if 'DIN41612' in fp:
            pos[r] = (A1[0], A1[1], 270)
        elif r in ufl:
            x, y, rot = pos[r] = UFL_AT[card](ufl.index(r))
            if card == 'MASTER':
                # label and reference to the right of the column
                w = 0.9 * len(val(r))
                labels.append((val(r), x + 3.3 + w / 2, y))
                refat[r] = (x + 3.3 + w + 2.2, y)
            else:
                labels.append((val(r), x, y - 3.4))
                refat[r] = (x, y + 3.4)
        elif r in FFCS:
            x, y, rot = pos[r] = FFCS[r]
            c = court(r, *pos[r])
            name = val(r).replace(' FFC', '')
            if rot == 270:
                # along the connector, reading upward
                labels.append((name, c[2] + 1.0, y, 1.0, 90))
                refat[r] = (c[2] + 2.4, y, 90)
            else:
                labels.append((name, x, c[3] + 1.0))
                refat[r] = (x, c[3] + 2.3)
        elif r in JACKS:
            pos[r] = JACKS[r][:3]
            labels.append((JACKS[r][3], 12.5, JACKS[r][4]))
    holes = [r for r in refs if r.startswith('H')]
    assert len(holes) == 4, holes
    for r, (x, y) in zip(holes, HOLES):
        pos[r] = (x, y, 0)
    assert all(r in pos for r in refs if r.startswith('J')), [r for r in refs if r.startswith('J') and r not in pos]
    fixed = set(pos)
    labels.append((card,) + NAME_AT[card] + (2.0,))
    # signal nets per part; rails and unconnected pins do not count as adjacency
    sig = {r: {n for _, _, _, n in geo[r]['pads'] if n and not is_rail(n) and len(nets[n]) > 1} for r in refs}
    on = collections.defaultdict(set)
    for r in refs:
        for n in sig[r]:
            on[n].add(r)
    # signal-flow distance of every part from the audio inputs; what hangs off the return input (the second
    # chain on the master card) comes after everything on the first
    dist = {}
    seen_n = set()
    for start, hop in (('IN', 0), ('RET', 100)):
        front = [r for r in refs if 'U.FL' in comps[r][1] and val(r).startswith(start)]
        while front:
            nxt = []
            for r in front:
                for n in sig[r] - seen_n:
                    seen_n.add(n)
                    for q in on[n]:
                        if q not in dist and q not in fixed:
                            dist[q] = hop
                            nxt.append(q)
            front, hop = nxt, hop + 1
    anchors = [r for r in refs if r.startswith('U')]
    module = [a for a in anchors if 'BTDR' in comps[a][1]]
    d_of = lambda r: dist.get(r, 9999)
    supply = [a for a in anchors if d_of(a) == 9999]
    reg = [a for a in supply if 'L78' in val(a)][0]
    pump = [a for a in supply if 'LTC660' in val(a)][0]
    loose = [r for r in refs if r not in fixed and r not in anchors]
    rail_of = lambda r: [n for _, _, _, n in geo[r]['pads'] if n and is_rail(n) and not n.endswith('GND')]
    decap = {r: rail_of(r)[0] for r in loose if r.startswith('C') and not sig[r] and rail_of(r)}
    owner = {}
    # decoupling: the regulator and the pump take the largest caps, the rest go round the ics on that rail
    for rail in (v5, n5, vd):
        told = {r: HINT[r] for r in decap if decap[r] == rail and r in HINT}
        owner.update(told)
        caps = sorted((r for r in decap if decap[r] == rail and r not in told),
                      key=lambda r: (-(geo[r]['crt'][2] - geo[r]['crt'][0]), natural(r)))
        first = ([reg, reg, pump] if rail == v5 else [pump]) + [a for a in supply if a not in (reg, pump)]
        if rail == vd:
            first = []
        ics = sorted((a for a in anchors if a not in supply and a not in told.values()
                      and any(n == rail for _, _, _, n in geo[a]['pads'])), key=natural)
        for i, c in enumerate(caps):
            owner[c] = first[i] if i < len(first) else ics[(i - len(first)) % len(ics)] if ics else pump
    # passives: the ic they share most signal nets with (the downstream one on a tie), then by adjacency
    for r in loose:
        if r in owner:
            continue
        score = collections.Counter(a for n in sig[r] for a in on[n] if a in anchors)
        if score:
            top = max(score.values())
            owner[r] = max((a for a in score if score[a] == top), key=lambda a: (d_of(a) != 9999, d_of(a), natural(a)))
    grew = True
    while grew:
        grew = False
        for r in loose:
            if r not in owner:
                score = collections.Counter(owner[q] for n in sig[r] for q in on[n] if q in owner)
                if score:
                    owner[r] = score.most_common(1)[0][0]
                    grew = True
    for r in loose:
        owner.setdefault(r, reg)          # the power led and its resistor
    for r in loose:
        if r.startswith('D') and any('PWR_LED' in n for n in sig[r]):
            EXTRA[r] = 'PWR'
    if level > 1:
        # no room for a reference above every passive: they go without, ics and transistors keep theirs
        HIDE.update(r for r in loose if len(geo[r]['pads']) == 2 and r not in EXTRA)
    if level == 3:
        HIDE.update(r for r in loose if len(geo[r]['pads']) == 2 and r not in EXTRA)
        HIDE.update(module)
        cl, rows, col = tiles(card, refs, anchors, loose, owner, decap, sig, on, d_of, supply, reg, pump, module,
                              pos, is_rail)
        for a in module:
            c = court(a, *pos[a])
            labels.append((a, (c[0] + c[2]) / 2, (c[1] + c[3]) / 2))
    else:
        cl = {}
        for a in anchors:
            mine = [r for r in loose if owner[r] == a and r not in BACK]
            sats = [r for r in mine if r not in decap]
            # 0603 passives with their reference above need 3 mm rows; the 0402 clusters keep 2.5 mm
            two = [r for r in sats if len(geo[r]['pads']) == 2]
            big = sum(0.7 < geo[r]['crt'][3] < 0.8 for r in two) > len(two) / 2 and a not in supply
            cl[a] = cluster(a, [(r, decap[r]) for r in mine if r in decap], sats, sig, 90 if a in module else 0,
                            ROWD if level > 1 else ROW06 if big else ROW, dense)
            cl[a].update(decaps=[(r, decap[r]) for r in mine if r in decap], sats=sats, pitch=ROW06 if big else ROW)
        # supply column beside the connector, top down from the 12 V pins
        col = [reg, pump] + [a for a in supply if a not in (reg, pump)]
        y = Y0
        colbox = []
        for a in col:
            c = cl[a]
            x = snap(SUPPLY_X - c['w']) - (GRID if snap(SUPPLY_X - c['w']) + c['w'] > SUPPLY_X else 0)
            colbox.append((x, y, x + c['w'], y + c['h']))
            for r, (px, py, rot) in c['pos'].items():
                pos[r] = (x + px, y + py, rot)
            y = snap(y + c['h'] + 2.0) + GRID
        assert y <= CARDH - 5.0, '%s: supply column runs off the card' % card
        x1 = min(court(r, *pos[r])[0] for a in col for r in cl[a]['pos']) - 2.0
        ysup = y
        x0, y0, y1 = X0[card], Y0, Y1
        # the reverb module sits at the front, low on the card by the out U.FL, pins inward; rows level with it
        # start beyond it
        block = None
        for a in module:
            c = cl[a]
            y = snap(Y1 - c['h']) - GRID
            for r, (px, py, rot) in c['pos'].items():
                pos[r] = (x0 + px, y + py, rot)
            block = (y - 1.0, y + c['h'] + 1.0, x0 + c['w'] + 1.0)
        if dense:
            y0, y1 = 2.5, CARDH - 2.5
        # signal clusters in flow order, in rows that snake down the card. a row beside the supply column stops
        # short of it, a row below it runs up to the connector
        # the rows are spread with the largest gap that still fits
        order = sorted((a for a in anchors if a not in supply and a not in module), key=lambda a: (d_of(a), natural(a)))

        def fill(todo, lim):
            row, w = [], 0.0
            while todo and (not row or w + cl[todo[0]]['w'] + 1.0 <= lim):
                w += cl[todo[0]]['w'] + 1.0
                row.append(todo.pop(0))
            return row

        def pack(gap):
            todo, rows, y = list(order), [], y0 + gap
            while todo:
                left = x0
                right = x1 if y < ysup else SUPPLY_X
                row = fill(list(todo), right - left)
                for _ in range(2):
                    h = max(cl[a]['h'] for a in row)
                    if block and y < block[1] and y + h > block[0]:
                        left = block[2]
                    row = fill(list(todo), right - left)
                del todo[:len(row)]
                rows.append((row, right - left, y, left))
                y += max(cl[a]['h'] for a in row) + max(gap, 0.5)
            return rows if y - max(gap, 0.5) + gap <= y1 else None

        rows = None
        gap = -1.0 if dense else 30.0
        while rows is None and gap >= 0:
            rows = pack(gap)
            gap -= 0.5
        if rows is None and not dense:
            raise OverflowError(card)
        if rows is None:
            # too full for rows: each cluster in flow order goes to the highest, then leftmost, free spot
            # everything already there is in the way: fixed parts, their labels, the supply clusters, the module
            taken = colbox + [court(r, *pos[r]) for r in fixed]
            for lab in labels:
                w = 0.9 * len(lab[0]) * (lab[3] if len(lab) > 3 else 1.0) / 2 + 0.5
                taken.append((lab[1] - w, lab[2] - 1.5, lab[1] + w, lab[2] + 1.5))
            if block:
                taken.append((0.0, block[0] + 0.5, block[2] - 0.5, block[1] - 0.5))
            nx, ny = int((SUPPLY_X - x0) / GRID), int((y1 - y0) / GRID)
            base = np.zeros((ny, nx), dtype=np.int32)
            cell = lambda v, o: min(max(int(round((v - o) / GRID)), 0), 10 ** 6)
            for q in taken:
                base[cell(q[1] - 0.5, y0):cell(q[3] + 0.5, y0), cell(q[0] - 0.5, x0):cell(q[2] + 0.5, x0)] = 1

            def fit(seq, hug, size=None):
                # clusters go down one by one; None when one has nowhere to go. plain: each at the highest, then
                # leftmost, free spot. hug: each where most of its outline touches what is already there (walls
                # count), which leaves fewer unusable gaps
                occ, spots = base.copy(), {}
                for a in seq:
                    w, h = size[a] if size else (cl[a]['w'], cl[a]['h'])
                    cw, ch = int(np.ceil((w + 0.5) / GRID)), int(np.ceil((h + 0.5) / GRID))
                    if cw > nx or ch > ny:
                        return None
                    wall = np.ones((ny + 2, nx + 2), dtype=np.int32)
                    wall[1:-1, 1:-1] = occ
                    s = np.zeros((ny + 3, nx + 3), dtype=np.int32)
                    s[1:, 1:] = wall.cumsum(0).cumsum(1)
                    win = lambda h, w: s[h:, w:] - s[:-h, w:] - s[h:, :-w] + s[:-h, :-w]
                    nj, ni = ny - ch + 1, nx - cw + 1
                    free = win(ch, cw)[1:1 + nj, 1:1 + ni] == 0
                    if not free.any():
                        return None
                    if hug:
                        flat, tall = win(1, cw), win(ch, 1)
                        touch = (flat[0:nj, 1:1 + ni] + flat[1 + ch:1 + ch + nj, 1:1 + ni]
                                 + tall[1:1 + nj, 0:ni] + tall[1:1 + nj, 1 + cw:1 + cw + ni])
                        j, i = divmod(int(np.where(free, touch, -1).argmax()), ni)
                    else:
                        j, i = divmod(int(free.argmax()), ni)
                    occ[j:j + ch, i:i + cw] = 1
                    spots[a] = (x0 + i * GRID, y0 + j * GRID)
                return spots

            def shuffled(size, limit):
                # flow order first; if that strands a cluster, the order is disturbed a little more each try
                rng = random.Random(1)
                spots = fit(order, False, size) or fit(order, True, size)
                tries = 0
                while spots is None and tries < limit:
                    tries += 1
                    noise = 1 + tries / 100.0
                    key = {a: i + rng.uniform(0, noise) for i, a in enumerate(order)}
                    spots = fit(sorted(order, key=key.get), tries % 2 == 0, size)
                return spots, tries

            short = OverflowError('%s: clusters do not fit (%.0f mm2 of clusters, %.0f mm2 free)'
                                  % (card, sum(cl[q]['w'] * cl[q]['h'] for q in order), (base == 0).sum() * GRID * GRID))
            if level == 1:
                # the clusters' outlines do not all fit, but their parts do: give every ic a plot somewhat smaller
                # than its cluster (as little smaller as will pack), put the ic in the middle of it, then lay the
                # parts out again on the card itself, where neighbours can share the gaps. all decoupling caps go
                # down first so each gets the spot at its pin
                ick = {a: keep(a, 0.0, 0.0, 0)[1] for a in order}
                spots = None
                for shrink in (0.95, 0.9, 0.85, 0.8, 0.75, 0.7):
                    # never narrower than the ic with a decoupling cap on either side
                    size = {a: (max(ick[a][2] - ick[a][0] + 8.0, cl[a]['w'] * shrink),
                                max(ick[a][3] - ick[a][1] + 1.5, cl[a]['h'] * shrink)) for a in order}
                    spots, tries = shuffled(size, 300)
                    if spots:
                        break
                if not spots:
                    raise short
                world = [keep(r, *pos[r], TOFF.get(r, 0.0)) for r in pos]
                for lab in labels:
                    w = 0.9 * len(lab[0]) * (lab[3] if len(lab) > 3 else 1.0) / 2 + 0.3
                    world.append(((lab[1] - w, lab[2] - 0.8, lab[1] + w, lab[2] + 0.8),) * 2)
                box = (x0, y0, SUPPLY_X, y1)
                at = {}
                for a in order:
                    at[a] = (snap(spots[a][0] + size[a][0] / 2 - (ick[a][0] + ick[a][2]) / 2),
                             snap(spots[a][1] + size[a][1] / 2 - (ick[a][1] + ick[a][3]) / 2))
                    pos[a] = at[a] + (0,)
                    world.append(keep(a, *pos[a]))
                for a in order:
                    pos.update(cluster(a, cl[a]['decaps'], [], sig, 0, cl[a]['pitch'], False, at[a], world, box)['pos'])
                for a in order:
                    pos.update(cluster(a, [], cl[a]['sats'], sig, 0, cl[a]['pitch'], False, at[a], world, box)['pos'])
                print('%s: ic plots at %.0f %% of the cluster outlines' % (card, shrink * 100))
            else:
                spots, tries = shuffled(None, 3000)
                if not spots:
                    raise short
                print('%s: dense packing found after %d reorderings' % (card, tries))
                for a in order:
                    for r, (px, py, rot) in cl[a]['pos'].items():
                        pos[r] = (spots[a][0] + px, spots[a][1] + py, rot)
            rows = [(order, 0.0, 0.0, 0.0)]
        for i, (row, lim, y, left) in enumerate(rows if len(rows[0][0]) < len(order) or len(rows) == 1 and rows[0][1] else []):
            gx = max(1.0, (lim - sum(cl[a]['w'] for a in row)) / (len(row) + 1))
            x = left + gx
            for a in (row if i % 2 == 0 else row[::-1]):
                c = cl[a]
                for r, (px, py, rot) in c['pos'].items():
                    pos[r] = (snap(x) + px, snap(y) + py, rot)
                x += c['w'] + gx
        rows = [row for row, lim, y, left in rows]
    group = {r: a for a in anchors for r in cl[a]['pos']}
    # back-side parts go under the pins they serve: decoupling caps first, then the input filters, each at
    # the free spot nearest the pads it connects to. holes of the front-side parts are kept clear
    holes_ = [(x + rotp(hx, hy, rot)[0], y + rotp(hx, hy, rot)[1], hr)
              for r, (x, y, rot) in pos.items() for hx, hy, hr in geo[r]['tht']]
    under = []
    todo = sorted((r for r in loose if r in BACK), key=lambda r: (r not in decap, geo[r]['crt'][2], natural(r)))
    HIDE.update(todo)
    while todo:
        for r in todo:
            want = {decap[r]} if r in decap else sig[r]
            near_ = [q for q in pos if q not in fixed and (r not in decap or q == owner[r])]
            t = [k for q in near_ for k in pads_at(q, *pos[q]) if k[0] in want]
            if t:
                break
        else:
            r = todo[0]
            t = [(None,) + pos[owner[r]][:2]]
        tn = collections.defaultdict(list)
        for n, tx, ty in t:
            tn[n].append((tx, ty))
        cx, cy = snap(sum(k[1] for k in t) / len(t)), snap(sum(k[2] for k in t) / len(t))
        best = None
        for rot in (0, 90, 180, 270):
            for j in range(-20, 21):
                for i in range(-20, 21):
                    x, y = cx + i * GRID, cy + j * GRID
                    cost = 0.01 * (abs(i) + abs(j)) + (abs(i) + abs(j)) * GRID * (None in tn)
                    for n, px, py in pads_at(r, x, y, rot):
                        if n in tn:
                            cost += min(abs(px - tx) + abs(py - ty) for tx, ty in tn[n])
                    if best and cost >= best[0]:
                        continue
                    c = court(r, x, y, rot)
                    if min(c[0], c[1]) < 1.5 or c[2] > CARDW - 1.5 or c[3] > CARDH - 1.5:
                        continue
                    if any(c[0] < q[2] + SPACE and q[0] < c[2] + SPACE and c[1] < q[3] + SPACE and q[1] < c[3] + SPACE
                           for q in under):
                        continue
                    if any(c[0] - 0.3 < hx + hr and hx - hr < c[2] + 0.3 and c[1] - 0.3 < hy + hr and hy - hr < c[3] + 0.3
                           for hx, hy, hr in holes_):
                        continue
                    best = (cost, x, y, rot)
        assert best, r
        pos[r] = best[1:]
        under.append(court(r, *pos[r]))
        group[r] = owner[r]
        todo.remove(r)
    # how far each small decoupling cap ended up from the supply pin it serves (bulk caps sit behind them)
    far = {}
    for c, rail in decap.items():
        a = [q for q in pads_at(c, *pos[c]) if q[0] == rail][0]
        t = [q for q in pads_at(owner[c], *pos[owner[c]]) if q[0] == rail]
        if t and geo[c]['crt'][2] < 1.6 and 'uF' not in comps[c][0]:
            far[c] = min(((a[1] - q[1]) ** 2 + (a[2] - q[2]) ** 2) ** 0.5 for q in t)
    far = {c: round(v, 1) for c, v in far.items() if v > 3.0} or round(max(far.values()), 1)
    return pos, group, labels, refat, rows, col, far


def silk(card, text, x, y, size=1.0, angle=0):
    X, Y, _ = xf(card, x, y)
    t = pcbnew.PCB_TEXT(b)
    t.SetTextAngleDegrees(angle)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(V(X, Y))
    t.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
    t.SetTextThickness(int(0.15 * size * MM))
    b.Add(t)


def edge_rect(x0, y0, x1, y1):
    r = pcbnew.PCB_SHAPE(b)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(V(x0, y0))
    r.SetEnd(V(x1, y1))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(int(0.1 * MM))
    b.Add(r)


def edge_hole(x, y):
    c = pcbnew.PCB_SHAPE(b)
    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetCenter(V(x, y))
    c.SetEnd(V(x + 0.3, y))
    c.SetLayer(pcbnew.Edge_Cuts)
    c.SetWidth(int(0.1 * MM))
    b.Add(c)


# panel outline: one slot between the cards, three 6 mm tabs with mouse-bite holes on a 1 mm pitch
PX, PY = CARDW, len(CARDS) * CARDH + (len(CARDS) - 1) * GAP
edge_rect(O, O, O + PX, O + PY)
my = O + CARDH + GAP / 2
TABS = (30.0, 80.0, 130.0)
edges = [O + 0.5] + [v for tc in TABS for v in (O + tc - 3.0, O + tc + 3.0)] + [O + CARDW - 0.5]
for s0, s1 in zip(edges[0::2], edges[1::2]):
    edge_rect(s0, my - GAP / 2, s1, my + GAP / 2)
for tc in TABS:
    for k in range(-2, 3):
        edge_hole(O + tc + k, my)

drawn = []
for card in CARDS:
    for level in (3, 0, 1, 2):
        try:
            pos, group, labels, refat, rows, col, far = plan(card, level)
            break
        except OverflowError as e:
            print('%s does not fit at level %d: %s' % (card, level, str(e)[:2500]))
    print('%s placed at level %d' % (card, level))
    for ref, (x, y, rot) in pos.items():
        X, Y, R = xf(card, x, y, rot)
        f = fps[ref]
        f.SetOrientationDegrees(R)
        f.SetPosition(V(X, Y))
        t = f.Reference()
        t.SetVisible(True)
        t.SetTextSize(pcbnew.VECTOR2I(int(TXT * MM), int(TXT * MM)))
        t.SetTextThickness(int(0.12 * MM))
        if ref in group and ref not in BACK:
            # reference above the part; a label (the power led's) follows it on the same line
            lx, ly = label_at(ref, x, y, rot)
            if ref in EXTRA:
                w, we = textw(ref), CHAR * len(EXTRA[ref])
                silk(card, EXTRA[ref], lx + (w - we) / 2 - 0.1, ly, TXT)
                lx -= (we + CHAR) / 2
            t.SetPosition(V(*xf(card, lx, ly)[:2]))
            t.SetTextAngleDegrees(0)
        elif ref in refat:
            t.SetPosition(V(*xf(card, *refat[ref][:2])[:2]))
            t.SetTextAngleDegrees(refat[ref][2] if len(refat[ref]) > 2 else 0)
        elif ref.startswith('H'):
            t.SetVisible(False)
        if ref in HIDE:
            t.SetVisible(False)
        c = court(ref, x, y, rot)
        (ax, ay, _), (zx, zy, _) = xf(card, c[0], c[1]), xf(card, c[2], c[3])
        drawn.append((card, ref, group.get(ref), min(ax, zx), min(ay, zy), max(ax, zx), max(ay, zy), ref in BACK))
    for lab in labels:
        silk(card, *lab)
    # card ground: thermal fill on the front, solid planes on the other three layers
    for ly in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetNet(net(PFX[card] + 'GND'))
        z.SetLayer(ly)
        z.SetZoneName('%s_GND_%s' % (card, b.GetLayerName(ly)))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if ly == pcbnew.F_Cu else pcbnew.ZONE_CONNECTION_FULL)
        z.SetLocalClearance(int(0.3 * MM))
        z.SetMinThickness(int(0.25 * MM))
        o = z.Outline()
        o.NewOutline()
        for x, y in ((0.5, 0.5), (CARDW - 0.5, 0.5), (CARDW - 0.5, CARDH - 0.5), (0.5, CARDH - 0.5)):
            X, Y, _ = xf(card, x, y)
            o.Append(int(round(X * MM)), int(round(Y * MM)))
        b.Add(z)
    print('%s: %d front + %d back' % (card, sum(r not in BACK for r in pos), sum(r in BACK for r in pos)))
    print('%s: %d parts; supply column: %s; signal rows: %s; decoupling caps over 3 mm from their pin (else the farthest): %s'
          % (card, len(pos), ' '.join(col), ' / '.join(' '.join(r) for r in rows), far))
assert len(drawn) == len(comps), (len(drawn), len(comps))
# ---- scripted copper for the tiled cards ----
# a grid router, 0.25 mm cells, moves at 0 / 45 / 90 degrees. layers: 0 front, 1 back, 2 inner 2 (inner 1
# stays a whole ground plane). inside a tile: supply stubs on the front, signals on the front with drops to
# the back. between tiles: long runs along the card on inner 2, across it on the back, short stubs on the front
# each map says which net may put the centre of a thing in a cell: -1 anyone, a net id only that net, -2 no one
# maps: sig / sup = front track 0.25 / 0.4, bsig / isig = back / inner track 0.25, via / back / inner = a via
# against front / back / inner copper
VIA_COST = 8.0
RES = 0.25
W_SIG, W_SUP, W_SPINE = 0.25, 0.4, 0.5
VIA_D, VIA_HOLE, CLR = 0.6, 0.3, 0.2
SLACK = 0.03                              # on top of every spacing, for the corners the grid cuts
SPINES = ('+5V', '-5V', '+5VD')           # inner-layer lines in each lane's channel, in this order
VIA_COST = 8.0
# cost of a step along the card, across it and diagonally, per layer, for the runs between tiles
FAR_COST = ((1.6, 1.6, 2.3), (3.0, 1.0, 2.6), (1.0, 3.0, 2.6))
LAYER = (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In2_Cu)
SPINE_Y = (0.75, 1.75, 2.75)
# where the lanes' lines are joined by a trunk on the back, and the span the taps stay in, between the trunks
TRUNK_X = {'FX': {'+5V': 137.0, '-5V': 9.5, '+5VD': 136.0}, 'MASTER': {'+5V': 137.0, '-5V': 43.0}}
TAP_X = {'FX': (11.5, 135.5), 'MASTER': (44.5, 135.5)}


def disc(rad):
    k = int(rad / RES) + 1
    return [(dj, di) for dj in range(-k, k + 1) for di in range(-k, k + 1)
            if (dj * dj + di * di) ** 0.5 * RES < rad + SLACK - 1e-9]


class Copper:
    def __init__(self, card):
        self.card = card
        self.x0, self.y0, _ = xf(card, 0.0, 0.0)
        self.nj, self.ni = int(CARDH / RES) + 1, int(CARDW / RES) + 1
        shape = (self.nj, self.ni)
        self.sig, self.sup, self.via, self.back, self.bsig, self.isig, self.inner = (
            np.full(shape, -1, dtype=np.int32) for _ in range(7))
        self.nopad = np.zeros(shape, dtype=bool)
        self.drilled = np.zeros(shape, dtype=bool)       # too close to a via's hole for another hole
        self.ids = {}
        # per layer: net -> cell -> what the net's copper there belongs to (a pad, a spine)
        self.tree = tuple(collections.defaultdict(dict) for _ in range(3))
        self.grounded = set()
        self.gcells = set()                             # cells of ground stubs that reach a via
        self.up = {}
        self.term = {}                                  # pad -> its cells
        self.cellpad = {}
        self.padnet = {}
        self.ops = []                                   # everything laid, for copying to the twin tile
        self.taps = collections.defaultdict(list)       # (lane, rail) -> tap x
        self.gvias = set()
        self.holes = set()                              # through-hole pads
        self.retry = []
        self.vias = {}
        self.laid = []                                  # [track, net, layer, first cell, last cell]
        self.failed = collections.Counter()
        p = PFX[card]
        self.gnd = p + 'GND'
        self.rails = [p + r for r in SPINES]
        halo = {'sig': (W_SIG / 2 + CLR), 'sup': (W_SUP / 2 + CLR), 'via': (VIA_D / 2 + CLR)}
        self.padarea = collections.defaultdict(set)     # net -> cells on its pads
        self.viacells = collections.defaultdict(set)
        # keep-out areas inside footprints (under the coax connectors) take no track and no via
        for ref, f in fps.items():
            if card_of[ref] != card:
                continue
            for z in f.Zones():
                if z.GetIsRuleArea():
                    bb = z.GetBoundingBox()
                    r = ((bb.GetLeft() / MM - self.x0), (bb.GetTop() / MM - self.y0),
                         (bb.GetRight() / MM - self.x0), (bb.GetBottom() / MM - self.y0))
                    for m, h in ((self.sig, W_SIG / 2), (self.sup, W_SUP / 2), (self.via, VIA_D / 2)):
                        self.block(m, self.cells(r, h + 0.1), -2)
        for ref, f in fps.items():
            if card_of[ref] != card:
                continue
            for pad in f.Pads():
                bb = pad.GetBoundingBox()
                r = ((bb.GetLeft() / MM - self.x0), (bb.GetTop() / MM - self.y0),
                     (bb.GetRight() / MM - self.x0), (bb.GetBottom() / MM - self.y0))
                n = pad.GetNetname()
                k = self.nid(n) if n else -2
                if n:
                    self.padarea[n].update(self.cells(r, 0.0))
                for m, h in ((self.sig, halo['sig']), (self.sup, halo['sup']), (self.via, halo['via'])):
                    self.block(m, self.cells(r, h + SLACK), k)
                self.nopad[self.window(r, VIA_D / 2)] = True
                hole = pad.GetDrillSize().x > 0
                if hole:
                    self.block(self.back, self.cells(r, max(halo['via'], W_SPINE / 2 + CLR) + SLACK), k)
                    self.block(self.bsig, self.cells(r, halo['sig'] + SLACK), k)
                    self.block(self.isig, self.cells(r, halo['sig'] + SLACK), k)
                    self.block(self.inner, self.cells(r, max(halo['via'], W_SPINE / 2 + CLR) + SLACK), k)
                if n:
                    key = (ref, pad.GetNumber(), round(r[0], 2), round(r[1], 2))
                    cs = [c for c in self.cells(r, -0.1) if self.sig[c] in (-1, k)
                          and pad.HitTest(V(self.x0 + c[1] * RES, self.y0 + c[0] * RES), 0)]
                    self.term[key], self.padnet[key] = cs, n
                    if hole:
                        self.holes.add(key)
                    for c in cs:
                        self.cellpad[c] = key
                        self.tree[0][n][c] = key
                        if hole:
                            self.tree[1][n][c] = self.tree[2][n][c] = key
        # the card edge
        for m in (self.sig, self.sup, self.via, self.bsig, self.isig):
            m[:4, :] = m[-4:, :] = -2
            m[:, :4] = m[:, -4:] = -2

    def nid(self, n):
        return self.ids.setdefault(n, len(self.ids))

    def window(self, r, grow):
        j0, j1 = int(np.ceil((r[1] - grow) / RES - 1e-6)), int(np.floor((r[3] + grow) / RES + 1e-6))
        i0, i1 = int(np.ceil((r[0] - grow) / RES - 1e-6)), int(np.floor((r[2] + grow) / RES + 1e-6))
        return slice(max(j0, 0), max(j1 + 1, 0)), slice(max(i0, 0), max(i1 + 1, 0))

    def cells(self, r, grow):
        sj, si = self.window(r, grow)
        return [(j, i) for j in range(sj.start, min(sj.stop, self.nj)) for i in range(si.start, min(si.stop, self.ni))]

    def block(self, m, cells, k):
        for c in cells:
            if k == -2 and 0 <= c[0] < self.nj and 0 <= c[1] < self.ni:
                m[c] = -2
            elif 0 <= c[0] < self.nj and 0 <= c[1] < self.ni:
                m[c] = k if m[c] in (-1, k) else -2

    def find(self, a):
        while self.up.setdefault(a, a) != a:
            self.up[a] = self.up[self.up[a]]
            a = self.up[a]
        return a

    def join(self, a, z):
        self.up[self.find(a)] = self.find(z)

    def via_ok(self, c, k, inpad=False):
        return (self.via[c] in (-1, k) and self.back[c] in (-1, k) and self.inner[c] in (-1, k) and not self.drilled[c]
                and (inpad or not self.nopad[c]))

    def path(self, k, src, goal, box, wide, layers=(0,), cost=None, aim=None):
        # cheapest way from any source to a goal inside box (j0, i0, j1, i1); bends and vias cost extra
        # src: (layer, cell). the result is a list of the same. cost: step costs per layer, see FAR_COST
        # aim: (j0, i0, j1, i1) around the goals, to search towards them
        maps = (self.sup if wide else self.sig, self.bsig, self.isig)
        inbox = lambda c: box[0] <= c[0] <= box[2] and box[1] <= c[1] <= box[3]
        ok = lambda ly, c: inbox(c) and maps[ly][c] in (-1, k)

        def far(c):
            if not aim:
                return 0.0
            dj, di = max(aim[0] - c[0], 0, c[0] - aim[2]), max(aim[1] - c[1], 0, c[1] - aim[3])
            return 1.6 * (max(dj, di) + 0.414 * min(dj, di))

        heap = [(far(c), 0.0, c, ly, -1) for ly, c in src if ly in layers and ok(ly, c)]
        best = {(c, ly, -1): 0.0 for _, _, c, ly, _ in heap}
        prev = {}
        heapq.heapify(heap)
        seen = 0
        while heap and seen < 1500000:
            _, d, c, ly, way = heapq.heappop(heap)
            if best.get((c, ly, way), 1e9) < d:
                continue
            seen += 1
            if goal(ly, c):
                out = [(ly, c)]
                while (c, ly, way) in prev:
                    c, ly, way = prev[(c, ly, way)]
                    out.append((ly, c))
                return out[::-1]
            if len(layers) > 1 and self.via_ok(c, k):
                for to in layers:
                    if to != ly and ok(to, c) and d + VIA_COST < best.get((c, to, -1), 1e9):
                        best[(c, to, -1)] = d + VIA_COST
                        prev[(c, to, -1)] = (c, ly, way)
                        heapq.heappush(heap, (d + VIA_COST + far(c), d + VIA_COST, c, to, -1))
            for w, (dj, di) in enumerate(((0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1))):
                e = (c[0] + dj, c[1] + di)
                if not ok(ly, e) or (dj and di and not (ok(ly, (c[0] + dj, c[1])) and ok(ly, (c[0], c[1] + di)))):
                    continue
                step = cost[ly][2 if dj and di else 1 if dj else 0] if cost else 1.414 if dj and di else 1.0
                nd = d + step + (0.6 if way not in (-1, w) else 0.0)
                if nd < best.get((e, ly, w), 1e9):
                    best[(e, ly, w)] = nd
                    prev[(e, ly, w)] = (c, ly, way)
                    heapq.heappush(heap, (nd + far(e), nd, e, ly, w))
        return None

    def lay(self, n, cells, wide, layer=0, record=True, owner=None):
        # a track through the cells, as few segments as possible
        k = self.nid(n)
        for c in cells:
            if layer:
                m, v = ((self.bsig, self.back), (self.isig, self.inner))[layer - 1]
                self.block(m, [(c[0] + dj, c[1] + di) for dj, di in D_SIG_SIG], k)
                self.block(v, [(c[0] + dj, c[1] + di) for dj, di in D_SIG_VIA], k)
                continue
            self.block(self.sig, [(c[0] + dj, c[1] + di) for dj, di in (D_SUP_SIG if wide else D_SIG_SIG)], k)
            self.block(self.sup, [(c[0] + dj, c[1] + di) for dj, di in (D_SUP_SUP if wide else D_SUP_SIG)], k)
            self.block(self.via, [(c[0] + dj, c[1] + di) for dj, di in (D_SUP_VIA if wide else D_SIG_VIA)], k)
        a = 0
        while a < len(cells) - 1:
            z = a + 1
            step = (cells[z][0] - cells[a][0], cells[z][1] - cells[a][1])
            while z + 1 < len(cells) and (cells[z + 1][0] - cells[z][0], cells[z + 1][1] - cells[z][1]) == step:
                z += 1
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(self.x0 + cells[a][1] * RES, self.y0 + cells[a][0] * RES))
            t.SetEnd(V(self.x0 + cells[z][1] * RES, self.y0 + cells[z][0] * RES))
            t.SetWidth(int((W_SUP if wide else W_SIG) * MM))
            t.SetLayer(LAYER[layer])
            t.SetNet(net(n))
            b.Add(t)
            self.laid.append([t, n, layer, cells[a], cells[z]])
            a = z
        if record:
            self.ops.append(('track', n, list(cells), wide, layer, owner))

    def drill(self, n, c, record=True, owner=None):
        k = self.nid(n)
        self.viacells[n].add(c)
        for m, d in ((self.sig, D_SIG_VIA), (self.sup, D_SUP_VIA), (self.via, D_VIA_VIA), (self.bsig, D_SIG_VIA),
                     (self.isig, D_SIG_VIA)):
            self.block(m, [(c[0] + dj, c[1] + di) for dj, di in d], k)
        for dj, di in D_HOLE:
            if 0 <= c[0] + dj < self.nj and 0 <= c[1] + di < self.ni:
                self.drilled[c[0] + dj, c[1] + di] = True
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(self.x0 + c[1] * RES, self.y0 + c[0] * RES))
        v.SetWidth(pcbnew.F_Cu, int(VIA_D * MM))
        v.SetDrill(int(VIA_HOLE * MM))
        v.SetNet(net(n))
        b.Add(v)
        self.vias[(n, c)] = v
        if record:
            self.ops.append(('via', n, c, owner))

    def link(self, key, box, wide=False, taps=None, far=False, aim=None):
        # join a pad (with whatever it is already joined to) to the rest of its net, or to a tap on its rail's
        # spine. taps: (spine node, row of the line, i0, i1). far: a run between tiles, over all three layers
        n = self.padnet[key]
        k = self.nid(n)
        me = self.find(key)
        src = [(ly, c) for ly in range(3) for c, o in self.tree[ly][n].items() if self.find(o) == me]
        tap = (lambda c: c[0] == taps[1] and taps[2] <= c[1] <= taps[3] and self.via_ok(c, k)) if taps else (lambda c: False)
        goal = lambda ly, c: (c in self.tree[ly][n] and self.find(self.tree[ly][n][c]) != me) or (ly == 0 and tap(c))
        if far:
            rest = [c for ly in range(3) for c, o in self.tree[ly][n].items() if self.find(o) != me]
            if not rest:
                return False
            if not aim:
                aim = (min(c[0] for c in rest), min(c[1] for c in rest), max(c[0] for c in rest), max(c[1] for c in rest))
            run = self.path(k, src, goal, box, False, (0, 1, 2), FAR_COST, aim)
        else:
            run = self.path(k, src, goal, box, wide, (0,) if wide else (0, 1))
        if not run:
            return False
        ly, end = run[-1]
        if end not in self.tree[ly][n]:
            self.drill(n, end, owner=taps[0])
            for ly_ in range(3):
                self.tree[ly_][n][end] = taps[0]
            self.taps[taps[0]].append(end[1] * RES)
        self.join(key, self.tree[ly][n][end])
        self.ops.append(('join', key, self.tree[ly][n][end]))
        # one track per stretch on a layer, a via at each change
        a = 0
        for z in range(1, len(run) + 1):
            if z == len(run) or run[z][0] != run[a][0]:
                cells = [c for _, c in run[a:z]]
                if len(cells) > 1:
                    self.lay(n, cells, wide, run[a][0], owner=key)
                for c in cells:
                    self.tree[run[a][0]][n].setdefault(c, key)
                if z < len(run):
                    self.drill(n, run[z][1], owner=key)
                    for ly_ in range(3):
                        self.tree[ly_][n].setdefault(run[z][1], key)
                a = z
        return True

    def ground(self, key, box, reach=14):
        # a ground pad to the planes: the nearest via already there, or a new one
        k = self.nid(self.gnd)
        goal = lambda c: c in self.gvias or c in self.gcells or self.via_ok(c, k)
        goal = lambda ly, c, g=goal: g(c)
        run = self.path(k, [(0, c) for c in self.term[key]], goal, box, False)
        if (not run or len(run) > reach) and reach > 14:
            # last resort on the second try: a via in the pad itself
            run = [(0, c) for c in self.term[key] if self.via_ok(c, k, True)][:1]
        if not run or len(run) > reach:
            return False
        cells = [c for _, c in run]
        if cells[-1] not in self.gvias and cells[-1] not in self.gcells:
            self.drill(self.gnd, cells[-1])
            self.gvias.add(cells[-1])
        self.gcells.update(cells)
        if len(cells) > 1:
            self.lay(self.gnd, cells, False)
        self.grounded.add(key)
        return True

    def tile(self, t):
        # rails first (they need the way to the channel), then the nets among the tile's own pads, shortest
        # first, then the ground vias
        x0, y0, x1, y1 = t['box']
        top = LANE_Y + t['lane'] * LANE + TILE_H
        box = (int(np.ceil(y0 / RES)), int(np.ceil(x0 / RES)), int(y1 / RES), int(x1 / RES))
        wide = (min(box[0], int(top / RES)), box[1], max(box[2], int((top + CHANNEL) / RES)), box[3])
        pads = [key for key in self.term if key[0] in t['parts']]
        mid = (top + CHANNEL / 2) / RES
        for key in sorted(pads, key=lambda q: abs(self.term[q][0][0] - mid) if self.term[q] else 0):
            n = self.padnet[key]
            if n in self.rails and self.term[key]:
                node = ('spine', t['lane'], n)
                row = int(round((top + SPINE_Y[self.rails.index(n)]) / RES))
                lim = (node, row, max(box[1], int(TAP_X[self.card][0] / RES)), min(box[3], int(TAP_X[self.card][1] / RES)))
                if not self.link(key, wide, True, lim):
                    self.failed[n] += 1
                    self.retry.append(('link', key, wide, True, lim, t['kind']))
        local = collections.defaultdict(list)
        for key in pads:
            if self.padnet[key] not in self.rails and self.padnet[key] != self.gnd and self.term[key]:
                local[self.padnet[key]].append(key)
        # a net that leaves the tile gets its port first, while there is still a way out: a via by one of
        # its pads, for the runs on the other layers to start from
        for n in sorted(local):
            if all(r in t['parts'] for r, _ in nets[n]):
                continue
            k = self.nid(n)
            runs = [self.path(k, [(0, c) for c in self.term[key]], lambda ly, c: self.via_ok(c, k), box, False)
                    for key in local[n]]
            runs = [(len(run), i) for i, run in enumerate(runs) if run and len(run) <= 20]
            if runs:
                key = local[n][min(runs)[1]]
                run = self.path(k, [(0, c) for c in self.term[key]], lambda ly, c: self.via_ok(c, k), box, False)
                cells = [c for _, c in run]
                self.drill(n, cells[-1], owner=key)
                if len(cells) > 1:
                    self.lay(n, cells, False, 0, owner=key)
                for c in cells:
                    self.tree[0][n].setdefault(c, key)
                for ly in (1, 2):
                    self.tree[ly][n].setdefault(cells[-1], key)
        span = lambda keys: (max(self.term[q][0][0] for q in keys) - min(self.term[q][0][0] for q in keys)
                             + max(self.term[q][0][1] for q in keys) - min(self.term[q][0][1] for q in keys))
        for n in sorted((n for n in local if len(local[n]) > 1), key=lambda n: span(local[n])):
            for key in local[n][1:]:
                if self.find(key) != self.find(local[n][0]) and not self.link(key, box):
                    self.failed[n] += 1
                    self.retry.append(('link', key, box, False, None, t['kind']))
        for key in pads:
            if self.padnet[key] == self.gnd and self.term[key] and key not in self.holes and not self.ground(key, wide):
                self.failed[self.gnd] += 1
                self.retry.append(('ground', key, wide, t['kind']))

    def again(self, kinds, grow=16):
        # second try for what found no way inside its tile: the same, with room to go round outside it
        start, done = len(self.ops), 0
        for item in [q for q in self.retry if q[-1] in kinds]:
            j0, i0, j1, i1 = item[2]
            box = (max(j0 - grow, 4), max(i0 - grow, 4), min(j1 + grow, self.nj - 5), min(i1 + grow, self.ni - 5))
            if item[0] == 'ground':
                ok = self.ground(item[1], box, 60)
            else:
                ok = self.link(item[1], box, item[3], item[4])
            if ok:
                done += 1
                self.failed[self.padnet[item[1]]] -= 1
                self.retry.remove(item)
        return done, self.ops[start:]

    def copy(self, ops, shift):
        # the same copper for the twin tile, `shift` cells down, on the other channel's nets
        sh = lambda c: (c[0] + shift, c[1])
        other = lambda o: (('spine', o[1] + 2, NETMAP.get(o[2], o[2])) if o[0] == 'spine'
                           else self.cellpad[sh(self.term[o][0])])
        skipped = 0
        for op in ops:
            if op[0] == 'join':
                self.join(other(op[1]), other(op[2]))
                continue
            n = NETMAP.get(op[1], op[1])
            k = self.nid(n)
            if op[0] == 'via':
                c = sh(op[2])
                if not self.via_ok(c, k):
                    skipped += 1
                    continue
                self.drill(n, c, False)
                own = other(op[3]) if op[3] is not None else c
                if n == self.gnd:
                    self.gvias.add(c)
                    self.grounded.add(self.cellpad.get(c))
                elif n in self.rails:
                    node = ('spine', [i for i in range(3) if abs(LANE_Y + i * LANE + TILE_H + CHANNEL / 2 - c[0] * RES) < 2][0], n)
                    for ly in range(3):
                        self.tree[ly][n][c] = node
                    self.taps[node].append(c[1] * RES)
                else:
                    for ly in range(3):
                        self.tree[ly][n].setdefault(c, own)
            else:
                cells = [sh(c) for c in op[2]]
                m = (self.sup if op[3] else self.sig, self.bsig, self.isig)[op[4]]
                if any(m[c] not in (-1, k) for c in cells):
                    skipped += 1
                    continue
                self.lay(n, cells, op[3], op[4], record=False)
                if n == self.gnd:
                    self.grounded.add(self.cellpad.get(cells[0]))
                for c in cells:
                    self.tree[op[4]][n].setdefault(c, other(op[5]) if op[5] is not None else cells[0])
        return skipped

    def split(self):
        # a track that starts in the middle of another is given a joint there: the other is cut in two
        # the same where a via sits on it
        ends = collections.defaultdict(set)
        for _, n, layer, a, z in self.laid:
            ends[(n, layer)].update((a, z))
            ends[(n, layer)].update(self.viacells[n])
        for item in list(self.laid):
            t, n, layer, a, z = item
            dj, di = np.sign(z[0] - a[0]), np.sign(z[1] - a[1])
            cuts = sorted((c for c in ends[(n, layer)] if c not in (a, z)
                           and (c[0] - a[0]) * di == (c[1] - a[1]) * dj
                           and min(a[0], z[0]) <= c[0] <= max(a[0], z[0]) and min(a[1], z[1]) <= c[1] <= max(a[1], z[1])),
                          key=lambda c: abs(c[0] - a[0]) + abs(c[1] - a[1]))
            for c in cuts:
                u = pcbnew.PCB_TRACK(b)
                u.SetStart(V(self.x0 + c[1] * RES, self.y0 + c[0] * RES))
                u.SetEnd(t.GetEnd())
                u.SetWidth(t.GetWidth())
                u.SetLayer(t.GetLayer())
                u.SetNet(net(n))
                b.Add(u)
                t.SetEnd(V(self.x0 + c[1] * RES, self.y0 + c[0] * RES))
                item[4] = c
                item = [u, n, layer, c, z]
                self.laid.append(item)
                t = u

    def prune(self):
        # take away track ends that lead nowhere (the rest of a stub a run branched off from): an end has to
        # be on a pad, a via or another track's end
        gone = 0
        # a port nothing left from on another layer goes first, then the stub that led to it
        used = {(n, c) for _, n, layer, a, z in self.laid if layer for c in (a, z)}
        for (n, c), v in list(self.vias.items()):
            if n != self.gnd and n not in self.rails and (n, c) not in used:
                b.Remove(v)
                del self.vias[(n, c)]
                self.viacells[n].discard(c)
                gone += 1
        while True:
            ends = collections.Counter((n, layer, c) for _, n, layer, a, z in self.laid for c in (a, z))
            loose = [item for item in self.laid
                     if any(ends[(item[1], item[2], c)] < 2 and c not in self.viacells[item[1]]
                            and c not in self.padarea[item[1]] for c in item[3:5])]
            if not loose:
                return gone
            for item in loose:
                b.Remove(item[0])
                self.laid.remove(item)
                gone += 1

    def spine_row(self, lane, r):
        return int(round((LANE_Y + lane * LANE + TILE_H + SPINE_Y[r]) / RES))

    def reserve(self, active):
        # active: the (lane, rail) pairs that have pads to feed. their lines run on inner 2 along the lane's
        # channel; a trunk on the back joins the lanes, with a via where it meets each line. the lines and
        # trunks are kept clear from the start and the junction vias drilled before anything else
        self.active = active
        for r, n in enumerate(self.rails):
            k = self.nid(n)
            lanes = [lane for lane in range(3) if (lane, n) in active]
            for lane in lanes:
                j = self.spine_row(lane, r)
                for m in (self.inner, self.isig):
                    self.block(m, [(j + dj, i) for dj in range(-2, 3) for i in range(self.ni)], k)
            if len(lanes) > 1:
                i = int(round(TRUNK_X[self.card][SPINES[r]] / RES))
                rows = [self.spine_row(lane, r) for lane in lanes]
                for m in (self.back, self.bsig):
                    self.block(m, [(j, i + di) for di in range(-2, 3) for j in range(rows[0] - 2, rows[-1] + 3)], k)
                for lane in lanes:
                    c = (self.spine_row(lane, r), i)
                    self.drill(n, c, False)
                    for ly in range(3):
                        self.tree[ly][n][c] = ('spine', lane, n)
                    self.taps[('spine', lane, n)].append(c[1] * RES)
                    self.join(('spine', lane, n), ('spine', lanes[0], n))

    def spines(self):
        # the lines the taps sit on, a segment from each tap to the next so every via is at a track end, and
        # the trunks
        def line(n, x0, y0, x1, y1, layer):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(self.x0 + x0, self.y0 + y0))
            t.SetEnd(V(self.x0 + x1, self.y0 + y1))
            t.SetWidth(int(W_SPINE * MM))
            t.SetLayer(layer)
            t.SetNet(net(n))
            b.Add(t)

        for r, n in enumerate(self.rails):
            lanes = [lane for lane in range(3) if (lane, n) in self.active]
            for lane in lanes:
                y = self.spine_row(lane, r) * RES
                xs = sorted(set(self.taps[('spine', lane, n)]))
                for a, z in zip(xs, xs[1:]):
                    line(n, a, y, z, y, pcbnew.In2_Cu)
            if len(lanes) > 1:
                x = TRUNK_X[self.card][SPINES[r]]
                ys = [self.spine_row(lane, r) * RES for lane in lanes]
                for a, z in zip(ys, ys[1:]):
                    line(n, x, a, x, z, pcbnew.B_Cu)

    def cable(self):
        # cable connector pads are too close together for the grid and for vias. the pads in use leave as
        # parallel stubs, fan out at 45 degrees to a 1 mm pitch and each ends on a via, so every one has its
        # way onto the other layers before anything else is routed. the outer ones turn first
        for ref in FFCS:
            if card_of.get(ref) != self.card:
                continue
            f = fps[ref]
            column = len({p.GetPosition().x for p in f.Pads() if p.GetNumber().isdigit()}) == 1
            mid = f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()
            pins = []
            for p in f.Pads():
                if not p.GetNumber().isdigit() or len(nets.get(p.GetNetname(), ())) < 2:
                    continue
                bb, q = p.GetBoundingBox(), p.GetPosition()
                x, y = q.x / MM - self.x0, q.y / MM - self.y0
                # u along the pad row, w into the card, both in cells; s the way in
                if column:
                    s = 1 if q.x > mid.x else -1
                    u, w0 = y, (bb.GetRight() if s > 0 else bb.GetLeft()) / MM - self.x0
                    w = x
                else:
                    s = 1 if q.y > mid.y else -1
                    u, w0 = x, (bb.GetBottom() if s > 0 else bb.GetTop()) / MM - self.y0
                    w = y
                assert abs(u / RES - round(u / RES)) < 0.05, (ref, p.GetNumber())
                pins.append([int(round(u / RES)), int(round(w / RES)), int(np.ceil(abs(w0 - w + s * 0.45) / RES)), s, p])
            pins.sort(key=lambda q: q[0])
            m = len(pins)
            # where each ends: at least 4 cells from the one before, in the same order, centred on the pads
            goal = [0]
            for a, z in zip(pins, pins[1:]):
                goal.append(goal[-1] + max(4, z[0] - a[0]))
            off = int(round(sum(q[0] - g for q, g in zip(pins, goal)) / m))
            goal = [g + off for g in goal]
            cell = (lambda u, w: (u, w)) if column else (lambda u, w: (w, u))
            # outermost first on each side, the ones that go straight last
            order = ([i for i in range(m) if goal[i] < pins[i][0]] + [i for i in reversed(range(m)) if goal[i] > pins[i][0]]
                     + [i for i in range(m) if goal[i] == pins[i][0]])
            for i in order:
                u, w, clear, s, p = pins[i]
                n = p.GetNetname()
                k = self.nid(n)
                shift = goal[i] - u
                step = int(np.sign(shift))
                done = None
                for straight in range(0, 40):
                    for tail in range(2, 14):
                        run = [(u, w + s * a) for a in range(clear + straight + 1)]
                        for d in range(1, abs(shift) + 1):
                            run.append((u + step * d, run[clear + straight][1] + s * d))
                        run += [(run[-1][0], run[-1][1] + s * a) for a in range(1, tail + 1)]
                        cells = [cell(*q) for q in run]
                        free = all(self.sig[c] in (-1, k) for c in cells[clear:])
                        corners = all(self.sig[cell(a[0], z[1])] in (-1, k) and self.sig[cell(z[0], a[1])] in (-1, k)
                                      for a, z in zip(run[clear:], run[clear + 1:]) if a[0] != z[0])
                        if free and corners and self.via_ok(cells[-1], k):
                            done = cells
                            break
                        if not (free and corners):
                            break
                    if done:
                        break
                assert done, 'no way out for %s pin %s' % (ref, p.GetNumber())
                key = [q_ for q_ in self.padnet if q_[0] == ref and q_[1] == p.GetNumber()][0]
                self.lay(n, done, False, 0, False)
                self.drill(n, done[-1], False)
                self.term[key] = [done[-1]]
                self.cellpad[done[-1]] = key
                for c in done:
                    self.tree[0][n][c] = key
                for ly in (1, 2):
                    self.tree[ly][n][done[-1]] = key
                if n == self.gnd:
                    self.gvias.add(done[-1])
                    self.grounded.add(key)


D_SIG_SIG = disc(W_SIG + CLR)
D_SUP_SIG = disc(W_SIG / 2 + W_SUP / 2 + CLR)
D_SUP_SUP = disc(W_SUP + CLR)
D_SIG_VIA = disc(W_SIG / 2 + VIA_D / 2 + CLR)
D_SUP_VIA = disc(W_SUP / 2 + VIA_D / 2 + CLR)
D_VIA_VIA = disc(VIA_D + CLR)
D_HOLE = disc(VIA_HOLE + 0.25)
for card in TILES:
    cu = Copper(card)
    ts = TILES[card]
    where = {r: t['lane'] for t in ts for r in t['parts']}
    cu.reserve({(where[key[0]], n) for key, n in cu.padnet.items() if n in cu.rails and key[0] in where})
    cu.cable()
    for t in ts:
        if t['kind'] == 'left':
            cu.tile(t)
    # the audio chain from tile to tile inside the left lane
    linked = left_failed = skipped = 0
    lefts = [t for t in ts if t['kind'] == 'left']
    shift = int(round(2 * LANE / RES))
    if lefts:
        xe = max(t['box'][2] for t in lefts)
        lane = (int(LANE_Y / RES), int(min(GEOM[card]['start']) / RES), int((LANE_Y + 2 * TILE_H + CHANNEL) / RES),
                int(xe / RES))
        mine = {r for t in lefts for r in t['parts']}
        chain = collections.defaultdict(list)
        for key, n in cu.padnet.items():
            if key[0] in mine and n not in cu.rails and n != cu.gnd and cu.term[key]:
                chain[n].append(key)
        for n, keys in sorted(chain.items()):
            for key in keys[1:]:
                if cu.find(key) != cu.find(keys[0]):
                    if cu.link(key, lane):
                        linked += 1
                    else:
                        cu.failed[n] += 1
        left_failed = sum(cu.failed.values())
        skipped = cu.copy(list(cu.ops), shift)
    for t in ts:
        if t['kind'] not in ('left', 'right'):
            cu.tile(t)
    # second tries come last so that they change nothing that was laid the first time
    fixed, new = cu.again(('left',))
    skipped += cu.copy(new, shift)
    fixed += cu.again(('shared', 'module', 'supply'))[0]
    # the runs between tiles and to the connectors, shortest first; then a ground via for every ground pad
    # outside the tiles
    whole = (4, 4, cu.nj - 5, cu.ni - 5)
    todo = collections.defaultdict(list)
    for key, n in cu.padnet.items():
        if n != cu.gnd and cu.term[key]:
            todo[n].append(key)
    reach = lambda keys: (max(cu.term[q][0][0] for q in keys) - min(cu.term[q][0][0] for q in keys)
                          + max(cu.term[q][0][1] for q in keys) - min(cu.term[q][0][1] for q in keys))
    far = 0
    for n in sorted(todo, key=lambda n: reach(todo[n])):
        for _ in todo[n]:
            groups = collections.defaultdict(list)
            for key in todo[n]:
                groups[cu.find(key)].append(key)
            if len(groups) < 2:
                break
            mine = min(groups.values(), key=len)
            at = cu.term[mine[0]][0]
            near_ = min((g for g in groups.values() if g is not mine),
                        key=lambda g: min(abs(cu.term[q][0][0] - at[0]) + abs(cu.term[q][0][1] - at[1]) for q in g))
            cs = [c for q in near_ for c in cu.term[q]]
            aim = (min(c[0] for c in cs), min(c[1] for c in cs), max(c[0] for c in cs), max(c[1] for c in cs))
            if not cu.link(mine[0], whole, far=True, aim=aim) and not cu.link(mine[0], whole, far=True):
                break
            far += 1
    for key, n in cu.padnet.items():
        if n == cu.gnd and cu.term[key] and key not in cu.holes and key not in cu.grounded:
            cu.ground(key, whole, 60)
    cu.split()
    pruned = cu.prune()
    cu.spines()
    # what is still open: per net, the groups of pads not yet joined (ground is made by the planes)
    groups = collections.defaultdict(set)
    for key, n in cu.padnet.items():
        if n != cu.gnd:
            groups[n].add(cu.find(key))
    open_ = {n: len(g) - 1 for n, g in groups.items() if len(g) > 1}
    print('%s second tries that worked: %d; still given up on: %s' % (card, fixed, {n: k for n, k in cu.failed.items() if k}))
    print('%s copper: %d tracks and vias laid, %d tile-to-tile links in the left lane, %d items not copied to the '
          'right lane, %d runs between tiles and to connectors, %d ground pads without a via'
          % (card, len(cu.ops), linked, skipped, far,
             sum(1 for key, n in cu.padnet.items() if n == cu.gnd and key not in cu.holes and key not in cu.grounded)))
    print('%s left for the autorouter: %d connections on %d nets: %s'
          % (card, sum(open_.values()), len(open_), ' '.join('%s(%d)' % (n.split('/')[-1], k) for n, k in sorted(open_.items()))))

b.Save(PCB)

if PNG:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig, ax = plt.subplots(figsize=(30, 38))
    for card in CARDS:
        x, y, _ = xf(card, 0, 0)
        ax.add_patch(Rectangle((x, y), CARDW, CARDH, fill=False, ec='k', lw=1.5))
        ax.text(x - 2, y + CARDH / 2, card, ha='center', va='center', rotation=90, fontsize=14)
    cmap = plt.get_cmap('tab20')
    idx = {}
    # back-side parts are drawn last, hatched, in their cluster's colour
    for card, ref, grp, x0, y0, x1, y1, back in sorted(drawn, key=lambda q: q[-1]):
        col = '0.75' if grp is None else cmap(idx.setdefault(TYPE.get(grp, grp), len(idx)) % 20)
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col, ec='k', lw=0.8 if back else 0.3, alpha=0.8,
                               hatch='////' if back else None))
        if not back:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, ref, ha='center', va='center', fontsize=4 if grp else 6)
    # the scripted copper on top: front red, back blue
    seg = {pcbnew.F_Cu: ([], []), pcbnew.B_Cu: ([], [])}
    for t in b.Tracks():
        if t.GetClass() == 'PCB_TRACK' and t.GetLayer() in seg:
            seg[t.GetLayer()][0].extend([t.GetStart().x / MM, t.GetEnd().x / MM, None])
            seg[t.GetLayer()][1].extend([t.GetStart().y / MM, t.GetEnd().y / MM, None])
        elif t.GetClass() == 'PCB_VIA':
            ax.add_patch(plt.Circle((t.GetPosition().x / MM, t.GetPosition().y / MM), VIA_D / 2, fc='0.2', ec='none'))
    ax.plot(*seg[pcbnew.B_Cu], color='#2060c0', lw=0.9, alpha=0.8)
    ax.plot(*seg[pcbnew.F_Cu], color='#c02020', lw=0.7)
    ax.set_xlim(O - 12, O + PX + 12)
    ax.set_ylim(O + PY + 5, O - 5)
    ax.set_aspect('equal')
    fig.savefig(PNG, dpi=110, bbox_inches='tight')

rpt = os.path.splitext(PCB)[0] + '.drc.json'
# zones are filled here: the python filler leaves copper on the connectors' unplated holes
# a ground pad that the front fill can reach with fewer than two spokes is joined solid instead, and the
# check is run again
for _ in range(4):
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors',
                    '--refill-zones', '--save-board',
                    '-o', rpt, PCB], check=False, capture_output=True)
    drc = json.load(open(rpt))
    starved = set()
    for v in drc.get('violations', []):
        if v['type'] == 'starved_thermal':
            starved.update(re.findall(r'Pad (\S+) \[[^\]]*\] of (\S+)', ' '.join(i['description'] for i in v['items'])))
    if not starved:
        break
    for pad, ref in starved:
        for p in fps[ref].Pads():
            if p.GetNumber() == pad:
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    print('solid ground connection on %d starved pads' % len(starved))
    b.Save(PCB)
# the few connections the scripted copper could not make go to the plugin autorouter, on the front, the back
# and inner 2 only, keeping everything laid here. from this point on the file on disk is ahead of the board
# in memory
ROUTER = os.path.expanduser('~/.local/share/kicad/10.0/3rdparty/plugins/com_github_drandyhaas_kicadroutingtools/'
                            'py_router/route.py')
left = sorted({m.group(1) for u in drc.get('unconnected_items', [])
               for m in [re.search(r'\[([^\]]*)\]', u['items'][0]['description'])] if m})
if left and os.path.exists(ROUTER):
    tmp = PCB + '.routed'
    run = subprocess.run([sys.executable, ROUTER, PCB, '--output', tmp, '--nets'] + left
                         + ['--layers', 'F.Cu', 'In2.Cu', 'B.Cu', '--track-width', '0.2', '--clearance', '0.2',
                            '--via-size', '0.6', '--via-drill', '0.3', '--grid-step', '0.05', '--max-ripup', '0',
                            '--escalation', 'off', '--strict-sizes', '--keep-input-copper', '--no-fix-drc-settings'],
                         env=dict(os.environ, KICAD_IMPROVEMENT_GATE='0'), capture_output=True, text=True)
    open(os.path.splitext(PCB)[0] + '.autoroute.log', 'w').write(run.stdout + run.stderr)
    if os.path.exists(tmp):
        os.replace(tmp, PCB)
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors',
                        '--refill-zones', '--save-board', '-o', rpt, PCB], check=False, capture_output=True)
        drc = json.load(open(rpt))
    print('autorouter asked for %d nets: %s' % (len(left), ' '.join(left)))
count = collections.Counter(v['type'] for v in drc.get('violations', []))
print('footprints: %d, drc: %s' % (len(b.GetFootprints()), dict(count)))
# kicad-cli stops listing unconnected items at 499: the netlist gives the real number of connections to route
links = sum(len(v) - 1 for v in nets.values())
gnd = sum(len(v) - 1 for n, v in nets.items() if n.endswith('GND'))
print('unconnected: %d listed by drc; connections to make from the netlist: %d (%d of them ground, made by the planes)'
      % (len(drc.get('unconnected_items', [])), links, gnd))
print('target types: %s' % {k: count.get(k, 0) for k in (
    'clearance', 'shorting_items', 'tracks_crossing', 'courtyards_overlap', 'hole_clearance', 'copper_edge_clearance',
    'starved_thermal', 'pth_inside_courtyard', 'invalid_outline')})
