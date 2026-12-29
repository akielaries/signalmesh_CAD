import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc d25 (In2, east moat column) and d24 (In5, column 164.4): last free south moat line on each layer
r = RT(sys.argv[1]); F = 'F.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def lane(net, ly, inner, outer, c, yb, xa, xi, end):
    r.path(net, ly, 0.1, inner, 0.09)
    ys = outer[-1][1]
    r.path(net, ly, 0.127, outer + [(c - ys, ys), (c - yb, yb), (xa + 0.3, yb), (xa, yb - 0.3), (xa, 104.5)], 0.127)
    d = abs(xa - xi)
    r.path(net, ly, 0.1, [(xa, 104.5)] + ([(xa, 104.3), (xi, 104.3 - d)] if d > 0.01 else []) + end, 0.09)
fan('FMC_D25', (164.4, 103.8), (164.8, 103.4)); fan('FMC_D24', (164.4, 104.6), (164.8, 104.2))
fan('FMC_D25', (123.5, 93.5), (124.0, 94.0), 0.45); fan('FMC_D24', (125.5, 98.5), (126.0, 99.0), 0.45)
lane('FMC_D25', 'In2.Cu', [(164.8, 103.4), (165.2, 103.8), (165.2, 107.0)], [(165.2, 107.0), (165.2, 107.428), (164.9, 107.728)],
     254.64, 109.078, 124.3, 124.4, [(124.4, 94.4), (124.0, 94.0)])
lane('FMC_D24', 'In5.Cu', [(164.8, 104.2), (164.4, 104.6), (164.4, 107.0)], [(164.4, 107.0), (164.4, 107.704), (164.1, 108.004)],
     256.16, 108.824, 126.1, 126.4, [(126.4, 99.4), (126.0, 99.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
