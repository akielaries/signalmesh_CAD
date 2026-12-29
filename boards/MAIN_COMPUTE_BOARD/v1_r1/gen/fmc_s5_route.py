import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# In5: fmc_d16 on ball row 102.2 (free now that the rdwr_b via is off the west moat), fmc_d22 beside d27/d24 on the
# south moat; d24 moves one line south and one fpga column west
r = RT(sys.argv[1]); F, I5 = 'F.Cu', 'In5.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def lane(net, inner, outer, c, yb, xa, xi, end):
    if inner: r.path(net, I5, 0.1, inner, 0.09)
    ys = outer[-1][1]
    r.path(net, I5, 0.127, outer + [(c - ys, ys), (c - yb, yb), (xa + 0.3, yb), (xa, yb - 0.3), (xa, 104.5)], 0.127)
    d = abs(xa - xi)
    r.path(net, I5, 0.1, [(xa, 104.5)] + ([(xa, 104.3), (xi, 104.3 - d)] if d > 0.01 else []) + end, 0.09)
fan('FMC_D16', (152.4, 102.2), (152.8, 101.8)); fan('FMC_D16', (129.5, 99.5), (130.0, 100.0), 0.45)
r.path('FMC_D16', I5, 0.1, [(152.8, 101.8), (152.4, 102.2), (149.9, 102.2)], 0.09)
r.path('FMC_D16', I5, 0.127, [(149.9, 102.2), (149.4, 102.2), (146.7, 99.5), (134.6, 99.5)], 0.127)
r.path('FMC_D16', I5, 0.1, [(134.6, 99.5), (130.5, 99.5), (130.0, 100.0)], 0.09)
fan('FMC_D22', (163.6, 105.4), (164.0, 105.8)); fan('FMC_D22', (125.5, 98.5), (126.0, 99.0), 0.45); fan('FMC_D24', (125.5, 96.5), (126.0, 97.0), 0.45)
lane('FMC_D22', [(164.0, 105.8), (164.0, 107.0)], [(164.0, 107.0), (164.0, 107.35), (163.346, 108.004)], 256.16, 108.824, 126.1, 126.4, [(126.4, 99.4), (126.0, 99.0)])
lane('FMC_D24', [], [(164.4, 107.0), (164.4, 107.5), (163.642, 108.258)], 256.52, 109.078, 125.75, 125.6, [(125.6, 97.4), (126.0, 97.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
