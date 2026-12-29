import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc d4-d15: ordered escapes at both packages, one shared bend west of the stm32, straight lanes across the channel
r = RT(sys.argv[1]); F, B, I2, I5 = 'F.Cu', 'B.Cu', 'In2.Cu', 'In5.Cu'
XS, XF, XB = 149.9, 134.6, 149.4
def lane(net, ly, stm, fpga):
    # stm: points from the ball or via to (XS, ys); fpga: points from (XF, yt) to the ball or via
    ys, yt = stm[-1][1], fpga[0][1]; d = abs(ys - yt)
    r.path(net, ly, 0.1, stm, 0.09)
    mid = [(XS, ys), (XB, ys)] + ([(XB - d, yt)] if d > 1e-6 else []) + [(XF, yt)]
    r.path(net, ly, 0.127, mid, 0.127)
    r.path(net, ly, 0.1, fpga, 0.09)
def via(net, x, y, d=0.4): r.via(net, x, y, d, 0.2, 0.09)
# front layer: outer two columns at both ends
lane('FMC_D4', F, [(151.6, 99.0), (XS, 99.0)], [(XF, 96.0), (132.0, 96.0), (131.5, 96.5)])
lane('FMC_D5', F, [(152.4, 99.0), (152.0, 99.4), (XS, 99.4)], [(XF, 98.0), (132.0, 98.0), (131.5, 97.5)])
lane('FMC_D10', F, [(152.4, 99.8), (152.0, 100.2), (XS, 100.2)], [(XF, 99.5), (132.5, 99.5)])
lane('FMC_D13', F, [(151.6, 104.6), (XS, 104.6)], [(XF, 100.5), (132.5, 100.5)])
lane('FMC_D15', F, [(152.4, 104.6), (152.0, 105.0), (XS, 105.0)], [(XF, 102.5), (132.5, 102.5)])
lane('FMC_D14', F, [(152.4, 105.4), (152.4, 105.85), (152.0, 106.25), (XS, 106.25)], [(XF, 103.0), (132.0, 103.0), (131.5, 102.5)])
# in2
lane('FMC_D6', I2, [(153.6, 99.4), (153.2, 99.0), (XS, 99.0)], [(XF, 94.5), (130.5, 94.5), (130.0, 95.0)])
r.path('FMC_D9', F, 0.1, [(131.5, 99.5), (132.0, 100.0), (134.0, 100.0)], 0.09); via('FMC_D9', 134.0, 100.0, 0.45)
lane('FMC_D9', I2, [(152.8, 100.2), (152.4, 100.6), (XS, 100.6)], [(XF, 100.0), (134.0, 100.0)])
r.path('FMC_D12', F, 0.1, [(131.5, 101.5), (132.0, 102.0), (134.0, 102.0)], 0.09); via('FMC_D12', 134.0, 102.0, 0.45)
lane('FMC_D12', I2, [(152.8, 101.0), (152.4, 101.4), (XS, 101.4)], [(XF, 102.0), (134.0, 102.0)])
# in5
lane('FMC_D7', I5, [(154.4, 99.4), (154.0, 99.0), (XS, 99.0)], [(XF, 96.0), (132.1, 96.0), (131.6, 95.5), (130.5, 95.5), (130.0, 96.0)])
lane('FMC_D8', I5, [(153.6, 100.2), (153.2, 100.6), (XS, 100.6)], [(XF, 97.5), (131.5, 97.5), (131.0, 97.0)])
# back: d11 alone, a via west of its ball and one beside aa20
r.path('FMC_D11', F, 0.1, [(151.6, 99.8), (150.75, 99.8)], 0.09); via('FMC_D11', 150.75, 99.8)
r.path('FMC_D11', F, 0.1, [(130.5, 101.5), (131.0, 102.0)], 0.09); via('FMC_D11', 131.0, 102.0, 0.45)
lane('FMC_D11', B, [(150.75, 99.8), (XS, 99.8)], [(XF, 102.5), (131.5, 102.5), (131.0, 102.0)])
r.path('GND', F, 0.2, [(132.5, 101.5), (133.3, 101.5)], 0.09); r.via('GND', 133.3, 101.5, 0.45, 0.2, 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
