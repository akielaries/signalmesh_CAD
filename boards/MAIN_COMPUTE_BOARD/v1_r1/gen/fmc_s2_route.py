import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc d20 and d18 on In2, south entry: stm32 rows 103.0 and 105.4, west at y 107.3/107.55, north into fpga columns
r = RT(sys.argv[1]); F, LY = 'F.Cu', 'In2.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def lane(net, inner, c, yb, xa, xi, end):
    r.path(net, LY, 0.1, inner, 0.09)
    x0, ys = inner[-1]
    r.path(net, LY, 0.127, [(x0, ys), (c - ys, ys), (c - yb, yb), (xa + 0.3, yb), (xa, yb - 0.3), (xa, 104.5)], 0.127)
    d = abs(xa - xi)
    r.path(net, LY, 0.1, [(xa, 104.5)] + ([(xa, 104.3), (xi, 104.3 - d)] if d > 0.01 else []) + end, 0.09)
fan('FMC_D20', (128.5, 97.5), (129.0, 98.0), 0.45); fan('FMC_D18', (126.5, 97.5), (127.0, 98.0), 0.45)
lane('FMC_D20', [(152.8, 103.4), (152.4, 103.0), (149.9, 103.0)], 252.4, 107.3, 128.6, 128.6, [(128.6, 98.4), (129.0, 98.0)])
lane('FMC_D18', [(154.4, 101.8), (154.8, 102.2), (154.8, 105.2), (154.6, 105.4), (149.9, 105.4)], 252.76, 107.554, 127.4, 127.4, [(127.4, 98.4), (127.0, 98.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
