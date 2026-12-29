import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc_d19 on In2 ball row 102.2, channel line 103.0, straight into a via at AB20 (fpga_irq0 moves to V20)
# rdwr_b leaves its moat via on line 101.8 and joins its 102.5 lane outside the courtyard
r = RT(sys.argv[1]); F, I2 = 'F.Cu', 'In2.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
r.path('FPGA_RDWR_B', I2, 0.1, [(150.5, 101.8), (149.9, 101.8)], 0.09)
r.path('FPGA_RDWR_B', I2, 0.127, [(149.9, 101.8), (149.5, 101.8), (148.8, 102.5), (134.6, 102.5)], 0.127)
fan('FMC_D19', (154.0, 103.0), (153.6, 102.6)); fan('FMC_D19', (130.5, 102.5), (131.0, 103.0), 0.45)
r.path('FMC_D19', I2, 0.1, [(153.6, 102.6), (153.2, 102.2), (149.9, 102.2)], 0.09)
r.path('FMC_D19', I2, 0.127, [(149.9, 102.2), (149.5, 102.2), (148.7, 103.0), (134.6, 103.0)], 0.127)
r.path('FMC_D19', I2, 0.1, [(134.6, 103.0), (131.0, 103.0)], 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
