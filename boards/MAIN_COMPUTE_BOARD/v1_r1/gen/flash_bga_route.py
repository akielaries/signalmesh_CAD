import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# qspi ends for the 24-ball flash: four data lanes bend east together and drop into the ball field on the back
r = RT(sys.argv[1]); F, B, I2 = 'F.Cu', 'B.Cu', 'In2.Cu'
W = 0.127
def ball(net, via, pad):
    r.via(net, via[0], via[1]); r.path(net, F, 0.15, [via, pad], 0.09)
r.path('QSPI_BK1_IO1', B, 0.1, [(155.6, 105.6), (157.0, 107.0)], 0.09)
r.path('QSPI_BK1_IO1', B, W, [(157.0, 107.0), (159.5, 109.5), (159.5, 109.55)])
r.path('QSPI_BK1_IO2', B, 0.1, [(156.4, 105.8), (157.6, 107.0)], 0.09)
r.path('QSPI_BK1_IO2', B, W, [(157.6, 107.0), (160.0, 109.4), (160.0, 112.05), (160.5, 112.55)])
r.path('QSPI_BK1_IO0', B, W, [(158.0, 106.3), (158.0, 107.0), (160.5, 109.5), (160.5, 110.55)])
r.path('QSPI_BK1_IO3', B, W, [(158.4, 106.3), (158.4, 107.0), (161.0, 109.6), (161.0, 111.05), (160.5, 111.55)])
r.path('QSPI_NCS', B, 0.1, [(160.0, 104.2), (159.6, 104.6), (159.6, 107.0)], 0.09)
r.path('QSPI_NCS', B, W, [(159.6, 107.0), (159.6, 107.65), (161.5, 109.55), (161.5, 108.61)])
r.path('QSPI_CLK', I2, W, [(156.0, 107.9), (160.85, 107.9), (162.5, 109.55)])
ball('QSPI_BK1_IO1', (159.5, 109.55), (160.0, 110.05)); ball('QSPI_BK1_IO0', (160.5, 110.55), (160.0, 111.05))
ball('QSPI_BK1_IO3', (160.5, 111.55), (160.0, 112.05)); ball('QSPI_BK1_IO2', (160.5, 112.55), (161.0, 112.05))
ball('QSPI_NCS', (161.5, 109.55), (161.0, 110.05)); ball('QSPI_CLK', (162.5, 109.55), (162.0, 110.05))
ball('GND', (162.48, 110.57), (162.0, 111.05)); ball('+3V3', (162.52, 111.53), (162.0, 112.05))
# decoupling on the back right at the supply balls
r.path('GND', B, 0.25, [(162.48, 110.57), (164.6, 110.57)]); r.path('+3V3', B, 0.25, [(162.52, 111.53), (164.6, 111.53)])
# ncs pull-up
r.path('+3V3', B, 0.25, [(161.5, 107.59), (161.5, 106.8)]); r.via('+3V3', 161.5, 106.8)
# usb host d- passes west of the ball field
r.path('USBH_DM', F, 0.11, [(161.2, 106.3), (158.4, 109.1), (158.4, 113.58), (158.1, 113.88), (155.66, 113.88)], 0.09)
# c96 stubs
r.path('+3V3', F, 0.25, [(160.63, 115.35), (161.23, 115.95), (161.47, 115.95)]); r.path('GND', F, 0.25, [(163.03, 115.95), (163.67, 115.95), (164.37, 116.65)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
