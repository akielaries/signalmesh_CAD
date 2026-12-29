import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc address, west group: in2 and front straight out, the three south-west balls north through the back-side columns
r = RT(sys.argv[1]); F, B, I2, I5 = 'F.Cu', 'B.Cu', 'In2.Cu', 'In5.Cu'
XS, XF, XB = 149.9, 134.6, 149.4
def lane(net, ly, stm, fpga):
    ys, yt = stm[-1][1], fpga[0][1]; d = abs(ys - yt)
    r.path(net, ly, 0.1, stm, 0.09)
    r.path(net, ly, 0.127, [(XS, ys), (XB, ys), (XB - d, yt), (XF, yt)], 0.127)
    r.path(net, ly, 0.1, fpga, 0.09)
lane('FMC_A10', F, [(152.4, 98.2), (152.0, 97.8), (XS, 97.8)], [(XF, 89.5), (132.5, 89.5)])
lane('FMC_A11', F, [(151.6, 98.2), (XS, 98.2)], [(XF, 90.5), (132.5, 90.5)])
lane('FMC_A6', I2, [(152.8, 97.0), (152.4, 96.6), (XS, 96.6)], [(XF, 86.5), (131.5, 86.5), (131.0, 87.0)])
lane('FMC_A7', I2, [(153.6, 97.0), (153.2, 97.4), (XS, 97.4)], [(XF, 87.5), (131.5, 87.5), (131.0, 88.0)])
lane('FMC_A8', I2, [(153.6, 97.8), (153.2, 98.2), (XS, 98.2)], [(XF, 88.5), (129.5, 88.5), (129.0, 88.0)])
# south-west trio: new vias for a17 and a18, then north on the back between the via columns
r.path('FMC_A17', F, 0.1, [(153.2, 104.6), (153.6, 105.0)], 0.09); r.via('FMC_A17', 153.6, 105.0, 0.4, 0.2, 0.09)
r.path('FMC_A18', F, 0.1, [(153.2, 105.4), (153.2, 105.9), (153.5, 106.2), (154.8, 106.2)], 0.09); r.via('FMC_A18', 154.8, 106.2, 0.4, 0.2, 0.09)
lane('FMC_A16', B, [(152.8, 104.2), (153.2, 103.8), (153.2, 97.4), (XS, 97.4)], [(XF, 89.5), (127.5, 89.5), (127.0, 89.0)])
lane('FMC_A17', B, [(153.6, 105.0), (154.0, 104.6), (154.0, 96.6), (XS, 96.6)], [(XF, 88.5), (128.5, 88.5), (128.0, 88.0)])
lane('FMC_A18', B, [(154.8, 106.2), (154.8, 95.8), (XS, 95.8)], [(XF, 87.5), (129.5, 87.5), (129.0, 87.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
