import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# three more stm32-fpga nets that fit the lane order: uart pair on in5 below the data lanes, rdwr_b on in2
r = RT(sys.argv[1]); F, B, I2, I5 = 'F.Cu', 'B.Cu', 'In2.Cu', 'In5.Cu'
XS, XF, XB = 149.9, 134.6, 149.4
def lane(net, ly, stm, fpga):
    ys, yt = stm[-1][1], fpga[0][1]; d = abs(ys - yt)
    r.path(net, ly, 0.1, stm, 0.09)
    r.path(net, ly, 0.127, [(XS, ys), (XB, ys), (XB - d, yt), (XF, yt)], 0.127)
    r.path(net, ly, 0.1, fpga, 0.09)
lane('MCU_UART_TX', I5, [(154.4, 102.6), (154.0, 103.0), (XS, 103.0)], [(XF, 100.5), (129.5, 100.5), (129.0, 101.0)])
lane('MCU_UART_RX', I5, [(155.2, 103.4), (154.8, 103.8), (XS, 103.8)], [(XF, 101.0), (132.8, 101.0), (132.3, 101.5), (130.5, 101.5), (130.0, 101.0)])
r.path('FPGA_RDWR_B', F, 0.1, [(151.6, 102.2), (150.75, 102.2)], 0.09); r.via('FPGA_RDWR_B', 150.75, 102.2, 0.4, 0.2, 0.09)
r.path('FPGA_RDWR_B', F, 0.1, [(129.5, 101.5), (130.0, 102.0)], 0.09); r.via('FPGA_RDWR_B', 130.0, 102.0, 0.45, 0.2, 0.09)
lane('FPGA_RDWR_B', I2, [(150.75, 102.2), (XS, 102.2)], [(XF, 102.5), (130.5, 102.5), (130.0, 102.0)])
r.path('FPGA_RDWR_B', B, 0.127, [(150.75, 102.2), (150.75, 108.55)], 0.127); r.via('FPGA_RDWR_B', 150.75, 108.55)
r.path('FPGA_RDWR_B', F, 0.127, [(150.75, 108.55), (152.0, 108.55)], 0.127)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:20]))
r.save(sys.argv[2])
