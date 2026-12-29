import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc east balls on In2 (free now that qspi_clk is on the back): two In2 columns for NE1 and CLK, two for D26 and D23,
# west along the south moat, below the channel capacitor vias, north into fpga columns x 124.6-126.6
# fmc_clk lands on U15 (IO_L14P_T2_SRCC_13), a clock-capable P pin
r = RT(sys.argv[1]); F, LY = 'F.Cu', 'In2.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def lane(net, inner, outer, c, yb, xa, xi, end):
    # inner: 0.1 path inside the stm32 courtyard; outer: its 0.127 continuation, ending on the moat line heading west
    r.path(net, LY, 0.1, inner, 0.09)
    ys = outer[-1][1]
    r.path(net, LY, 0.127, outer + [(c - ys, ys), (c - yb, yb), (xa + 0.3, yb), (xa, yb - 0.3), (xa, 104.5)], 0.127)
    d = abs(xa - xi)
    r.path(net, LY, 0.1, [(xa, 104.5)] + ([(xa, 104.3), (xi, 104.3 - d)] if d > 0.01 else []) + end, 0.09)
fan('FMC_CLK', (163.6, 101.4), (163.2, 101.8)); fan('FMC_D26', (163.6, 103.8), (164.0, 103.4)); fan('FMC_D23', (163.6, 104.6), (164.0, 104.2))
for net, ball, via in (('FMC_NE1', (126.5, 96.5), (127.0, 97.0)), ('FMC_CLK', (125.5, 97.5), (126.0, 98.0)), ('FMC_D26', (125.5, 99.5), (126.0, 100.0)), ('FMC_D23', (124.5, 98.5), (125.0, 99.0))):
    fan(net, ball, via, 0.45)
lane('FMC_NE1', [(163.2, 101.0), (162.8, 101.4), (160.8, 101.4), (160.4, 101.8), (160.4, 106.3), (160.0, 106.7), (149.9, 106.7)], [(149.9, 106.7)],
     253.2, 107.808, 127.1, 126.6, [(126.6, 97.4), (127.0, 97.0)])
lane('FMC_CLK', [(163.2, 101.8), (162.8, 102.2), (161.6, 102.2), (161.2, 102.6), (161.2, 106.56), (160.8, 106.96), (149.9, 106.96)], [(149.9, 106.96)],
     253.56, 108.316, 126.1, 126.4, [(126.4, 98.4), (126.0, 98.0)])
lane('FMC_D26', [(164.0, 103.4), (163.6, 103.8), (163.6, 106.92)], [(163.6, 106.92), (163.3, 107.22)],
     253.92, 108.57, 125.75, 125.6, [(125.6, 100.4), (126.0, 100.0)])
lane('FMC_D23', [(164.0, 104.2), (164.4, 104.6), (164.4, 107.0)], [(164.4, 107.0), (164.4, 107.174), (164.1, 107.474)],
     254.28, 108.824, 124.6, 124.6, [(124.6, 99.4), (125.0, 99.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
