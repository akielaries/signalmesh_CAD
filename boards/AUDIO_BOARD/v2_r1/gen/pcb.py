import atexit
import collections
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

# audio v2 panel from the netlist, placement only: two 160 x 100 mm cards, one above the other, on a
# snap-apart panel. each card is placed in card-local coordinates: front edge at x = 0, backplane connector on
# the rear edge at x = 160, y down; xf() turns that into panel coordinates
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
NAME_AT = (80.0, 95.5)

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


def near(ref, targets, rects, free=False, pitch=ROW, tight=False, ax=0.0, box=None):
    # best free spot for ref: its pads as close as possible to the target pads on the same nets
    # passives sit in rows (ROW pitch about the ic), decoupling caps (free) anywhere on the grid
    # ax: x of the ic the part belongs to. box: (x0, y0, x1, y1) the part has to stay inside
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
                if box and (k[0][0] < box[0] or k[0][1] < box[1] or k[0][2] > box[2] or k[0][3] > box[3]):
                    continue
                if tight and not free:
                    cost += TIGHT * (max(0.0, bx0 - k[1][0]) + max(0.0, k[1][2] - bx1)
                                   + max(0.0, by0 - k[1][1]) + max(0.0, k[1][3] - by1))
                    if best and cost >= best[0]:
                        continue
                if any(hit(k, r) for r in rects):
                    continue
                best = (cost, x, y, rot)
    if not best:
        raise OverflowError('no room near its pins for ' + ref)
    return best[1:]


def cluster(anchor, decaps, sats, sig, rot=0, pitch=ROW, tight=False, at=(0.0, 0.0), world=None, box=None):
    # anchor ic at the origin; its decoupling caps go down first, right at their supply pins, then the
    # passives in order of how directly they connect to it
    # with world (the keep-outs of everything already on the card, the ic at `at` among them) the parts go
    # straight onto the card, sharing the room with their neighbours, and card positions come back
    pos = {anchor: (at[0], at[1], rot)}
    rects = world if world is not None else [keep(anchor, 0.0, 0.0, rot)]

    def put(ref, targets, free=False):
        pos[ref] = near(ref, targets, rects, free, pitch, tight, at[0], box)
        if free:
            TOFF[ref] = outward(ref, pos[ref][0] - at[0], *pos[ref][1:])
        rects.append(keep(ref, *pos[ref], TOFF.get(ref, 0.0)))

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


def plan(card, level=0):
    # level 0: clusters in rows. 1, for a card that does not fit in rows: clusters packed for area, each put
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
    labels.append((card,) + NAME_AT + (2.0,))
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
    for level in (0, 1, 2):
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
b.Save(PCB)

if PNG:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig, ax = plt.subplots(figsize=(22, 22))
    for card in CARDS:
        x, y, _ = xf(card, 0, 0)
        ax.add_patch(Rectangle((x, y), CARDW, CARDH, fill=False, ec='k', lw=1.5))
        ax.text(x - 2, y + CARDH / 2, card, ha='center', va='center', rotation=90, fontsize=14)
    cmap = plt.get_cmap('tab20')
    idx = {}
    # back-side parts are drawn last, hatched, in their cluster's colour
    for card, ref, grp, x0, y0, x1, y1, back in sorted(drawn, key=lambda q: q[-1]):
        col = '0.75' if grp is None else cmap(idx.setdefault(grp, len(idx)) % 20)
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col, ec='k', lw=0.8 if back else 0.3, alpha=0.8,
                               hatch='////' if back else None))
        if not back:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, ref, ha='center', va='center', fontsize=4 if grp else 6)
    ax.set_xlim(O - 12, O + PX + 12)
    ax.set_ylim(O + PY + 5, O - 5)
    ax.set_aspect('equal')
    fig.savefig(PNG, dpi=110, bbox_inches='tight')

rpt = os.path.splitext(PCB)[0] + '.drc.json'
# zones are filled here: the python filler leaves copper on the connectors' unplated holes
# a ground pad that the front fill can reach with fewer than two spokes is joined solid instead, and the
# check is run again
for _ in range(4):
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '--refill-zones', '--save-board',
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
count = collections.Counter(v['type'] for v in drc.get('violations', []))
print('footprints: %d, drc: %s' % (len(b.GetFootprints()), dict(count)))
# kicad-cli stops listing unconnected items at 499: the netlist gives the real number of connections to route
links = sum(len(v) - 1 for v in nets.values())
gnd = sum(len(v) - 1 for n, v in nets.items() if n.endswith('GND'))
print('unconnected: %d listed by drc; connections to make from the netlist: %d (%d of them ground, made by the planes)'
      % (len(drc.get('unconnected_items', [])), links, gnd))
print('target types: %s' % {k: count.get(k, 0) for k in ('courtyards_overlap', 'pth_inside_courtyard',
                                                         'copper_edge_clearance', 'invalid_outline')})
