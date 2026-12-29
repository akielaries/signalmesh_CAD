import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc_d16 is a second-column ball: it leaves on the front between the outer balls and takes the front lane on
# line 99.5 to W22; fmc_d10 moves one line north to V22; fmc_d17 takes the freed In5 row 102.2 and W19
# rdwr_b (outer ball) drops to In2 at a via in the west moat instead of inside the ball field
r = RT(sys.argv[1]); F, I2, I5 = 'F.Cu', 'In2.Cu', 'In5.Cu'
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
r.via('FPGA_RDWR_B', 150.5, 101.8, 0.4, 0.2, 0.09)
r.path('FPGA_RDWR_B', F, 0.1, [(151.6, 102.2), (150.9, 102.2), (150.5, 101.8)], 0.09)
r.path('FPGA_RDWR_B', I2, 0.1, [(150.5, 101.8), (150.1, 102.2), (149.9, 102.2)], 0.09)
r.path('FMC_D10', F, 0.127, [(149.4, 100.2), (147.7, 98.5), (134.6, 98.5)], 0.127)
r.path('FMC_D10', F, 0.1, [(134.6, 98.5), (132.5, 98.5)], 0.09)
r.path('FMC_D16', F, 0.1, [(152.4, 102.2), (152.0, 102.6), (149.9, 102.6)], 0.09)
r.path('FMC_D16', F, 0.127, [(149.9, 102.6), (149.5, 102.6), (146.4, 99.5), (134.6, 99.5)], 0.127)
r.path('FMC_D16', F, 0.1, [(134.6, 99.5), (132.5, 99.5)], 0.09)
fan('FMC_D17', (153.2, 102.2), (152.8, 102.6)); fan('FMC_D17', (129.5, 99.5), (130.0, 100.0), 0.45)
r.path('FMC_D17', I5, 0.1, [(152.8, 102.6), (152.4, 102.2), (149.9, 102.2)], 0.09)
r.path('FMC_D17', I5, 0.127, [(149.9, 102.2), (149.4, 102.2), (146.7, 99.5), (134.6, 99.5)], 0.127)
r.path('FMC_D17', I5, 0.1, [(134.6, 99.5), (130.5, 99.5), (130.0, 100.0)], 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
