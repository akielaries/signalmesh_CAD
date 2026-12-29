import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc south group on In5: leave the stm32 on its two southern rows and the south moat, run west below the
# decoupling vias (y 107.3-108.6), then turn north into the fpga's south columns
r = RT(sys.argv[1]); F, I5 = 'F.Cu', 'In5.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def lane(net, inner, ys, c, yb, xa, xi, end):
    # inner: 0.1 path inside the stm32 courtyard ending on (149.9, ys) or below the courtyard
    # c = x + y of the 45 degree drop to the band line yb; xa = approach column, xi = column inside the fpga
    r.path(net, I5, 0.1, inner, 0.09)
    x0, y0 = inner[-1]
    pts = [(x0, y0)] + ([(x0 - (ys - y0), ys)] if abs(ys - y0) > 0.01 else []) + [(c - ys, ys), (c - yb, yb), (xa + 0.3, yb), (xa, yb - 0.3), (xa, 104.5)]
    r.path(net, I5, 0.127, pts, 0.127)
    # the small step onto the ball-field line is made inside the courtyard, where the 0.1 mm rule applies
    d = abs(xa - xi)
    r.path(net, I5, 0.1, [(xa, 104.5)] + ([(xa, 104.3), (xi, 104.3 - d)] if d > 0.01 else []) + end, 0.09)
fan('FMC_A12', (158.8, 104.6), (159.2, 105.0)); fan('FMC_D21', (162.0, 104.6), (162.4, 104.2))
for net, ball, via in (('FMC_A13', (128.5, 101.5), (129.0, 102.0)), ('FMC_A12', (128.5, 102.5), (129.0, 103.0)), ('FMC_A14', (128.5, 98.5), (129.0, 99.0)),
                       ('FMC_A15', (127.5, 99.5), (128.0, 100.0)), ('FMC_D21', (127.5, 97.5), (128.0, 98.0)), ('FMC_D27', (126.5, 99.5), (127.0, 100.0))):
    fan(net, ball, via, 0.45)
lane('FMC_A13', [(159.2, 104.2), (158.8, 104.6), (149.9, 104.6)], 104.6, 254.0, 107.3, 129.4, 129.4, [(129.4, 102.4), (129.0, 102.0)])
lane('FMC_A12', [(159.2, 105.0), (158.8, 105.4), (149.9, 105.4)], 105.4, 254.36, 107.554, 129.0, 129.0, [(129.0, 103.0)])
lane('FMC_A14', [(159.2, 103.4), (159.6, 103.8), (159.6, 106.2), (159.2, 106.6), (149.9, 106.6)], 106.6, 254.72, 107.808, 128.7, 128.6, [(128.6, 99.4), (129.0, 99.0)])
lane('FMC_A15', [(160.0, 103.4), (160.4, 103.8), (160.4, 106.46), (160.0, 106.86), (149.9, 106.86)], 106.86, 255.08, 108.062, 128.4, 128.4, [(128.4, 100.4), (128.0, 100.0)])
lane('FMC_D21', [(162.4, 104.2), (162.8, 104.6), (162.8, 107.05)], 107.45, 255.44, 108.316, 127.6, 127.6, [(127.6, 98.4), (128.0, 98.0)])
lane('FMC_D27', [(163.2, 103.4), (163.6, 103.8), (163.6, 107.05)], 107.75, 255.8, 108.57, 127.3, 127.4, [(127.4, 100.4), (127.0, 100.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
