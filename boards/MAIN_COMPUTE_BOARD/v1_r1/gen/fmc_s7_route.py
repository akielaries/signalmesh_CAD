import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc_noe: outer-column ball, so it leaves on the front, runs down the east side outside the courtyard and drops to
# In2 as the outermost south lane; fmc_d23/d25 step one fpga column east inside the courtyard to make room
# fmc_a5: back layer, north out of the ball field beside the qspi columns, north moat, channel, fpga row 86.5
r = RT(sys.argv[1]); F, I2, B = 'F.Cu', 'In2.Cu', 'B.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
r.via('+3V3', 154.16, 109.25, 0.45, 0.2, 0.127)
r.path('+3V3', F, 0.2, [(154.94, 108.17), (154.3, 108.17), (154.16, 108.31), (154.16, 109.25)], 0.127)
r.path('FMC_D23', I2, 0.1, [(124.6, 104.5), (124.6, 104.4), (125.4, 103.6), (125.4, 99.4), (125.0, 99.0)], 0.09)
fan('FMC_D25', (124.5, 95.5), (125.0, 96.0), 0.45)
r.path('FMC_D25', I2, 0.1, [(124.3, 104.5), (124.3, 104.3), (124.6, 104.0), (124.6, 96.4), (125.0, 96.0)], 0.09)
fan('FMC_NOE', (123.5, 93.5), (124.0, 94.0), 0.45)
r.path('FMC_NOE', F, 0.1, [(164.4, 101.4), (165.9, 101.4)], 0.09)
r.path('FMC_NOE', F, 0.127, [(165.9, 101.4), (166.0, 101.4), (166.3, 101.7), (166.3, 108.49)], 0.127)
r.via('FMC_NOE', 166.3, 108.49, 0.45, 0.2, 0.127)
r.path('FMC_NOE', I2, 0.127, [(166.3, 108.49), (147.15, 108.49), (146.054, 109.586), (124.34, 109.586), (124.04, 109.286), (124.04, 104.5)], 0.127)
r.path('FMC_NOE', I2, 0.1, [(124.04, 104.5), (124.04, 104.2), (124.4, 103.84), (124.4, 94.4), (124.0, 94.0)], 0.09)
r.path('FMC_A5', B, 0.1, [(158.4, 94.6), (158.8, 94.2), (158.8, 91.8), (158.5, 91.5), (149.9, 91.5)], 0.09)
r.path('FMC_A5', B, 0.127, [(149.9, 91.5), (145.5, 91.5), (141.2, 87.2), (139.2, 87.2), (138.5, 86.5), (134.6, 86.5)], 0.127)
r.path('FMC_A5', B, 0.1, [(134.6, 86.5), (126.5, 86.5), (126.0, 87.0)], 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
