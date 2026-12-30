import json, math, re, sys, collections
import pcbnew
from rt import RT
# bga fan-out as a matching problem: every ball that needs a via gets one of its four diagonal via spots, one via
# per spot. reports, for the balls that have no spot today, whether shuffling neighbours' vias could free one
r = RT(sys.argv[1]); mm = pcbnew.ToMM
need = set(sys.argv[3:])
for ref, pitch, vd in (('U11', 0.8, 0.4), ('U100', 1.0, 0.45)):
    u = r.b.FindFootprintByReference(ref); balls = {}
    for p in u.Pads():
        balls[p.GetNumber()] = (mm(p.GetPosition().x), mm(p.GetPosition().y), p.GetNetname().split('/')[-1])
    spot_of = lambda x, y: (round(x, 2), round(y, 2))
    occ = {}                                    # spot -> via net
    xs = [b[0] for b in balls.values()]; ys = [b[1] for b in balls.values()]
    for v in r.vi:
        if min(xs) - pitch < v[0] < max(xs) + pitch and min(ys) - pitch < v[1] < max(ys) + pitch:
            # snap to the nearest diagonal spot
            bx = min(balls.values(), key=lambda b: math.hypot(b[0] - v[0], b[1] - v[1]))
            for dx in (-pitch / 2, pitch / 2):
                for dy in (-pitch / 2, pitch / 2):
                    if math.hypot(bx[0] + dx - v[0], bx[1] + dy - v[1]) < 0.2: occ[spot_of(bx[0] + dx, bx[1] + dy)] = v[3]
    def spots(b): return [spot_of(b[0] + dx, b[1] + dy) for dx in (-pitch / 2, pitch / 2) for dy in (-pitch / 2, pitch / 2)]
    def blocked(s, ignore):
        # copper of other nets (not vias at spots) that rules the spot out on any layer
        for t in r.tr:
            if t[6] in ignore: continue
            if r.pseg(s[0], s[1], *t[1:5]) < t[5] / 2 + vd / 2 + 0.09: return t[6]
        for p in r.pd:
            if p[4] in ignore or p[6].startswith(ref + '.'): continue
            if math.hypot(s[0] - min(max(s[0], p[0]), p[2]), s[1] - min(max(s[1], p[1]), p[3])) < vd / 2 + 0.09: return p[6]
        return None
    owner = {}                                   # spot -> ball that owns the via there
    for n, b in balls.items():
        for s in spots(b):
            if occ.get(s) == b[2] and b[2] and not b[2].startswith('unconnected'): owner.setdefault(s, n)
    have = {n: s for s, n in owner.items()}
    stuck = [n for n, b in balls.items() if b[2] in need and n not in have]
    print(ref, 'balls', len(balls), 'vias at spots', len(occ), 'stuck balls without a via:', [(n, balls[n][2]) for n in stuck])
    # augmenting path: a ball may take a spot whose only obstruction is the via of a ball that can itself move on
    def try_ball(n, seen, depth=0):
        b = balls[n]
        for s in spots(b):
            if s in seen: continue
            o = occ.get(s)
            if o is None:
                why = blocked(s, {b[2]})
                if why is None: return [(n, s)]
                continue
            m = owner.get(s)
            if m is None or depth > 3: continue        # a via that is not a neighbour's fan-out: leave it
            if blocked(s, {b[2], o}) is not None: continue
            sub = try_ball(m, seen | {s}, depth + 1)
            if sub: return [(n, s)] + sub
        return None
    for n in stuck:
        path = try_ball(n, set())
        print('   %-5s %-16s %s' % (n, balls[n][2], ' ; '.join('%s(%s) -> via at %s' % (m, balls[m][2], s) for m, s in path) if path else 'no chain of moves found'))
