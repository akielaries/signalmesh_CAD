import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# rdwr_b: fan-out via inside the ball field, pull-up R70 on the back beside the fpga end of the lane
r = RT(sys.argv[1]); F, I2, B = 'F.Cu', 'In2.Cu', 'B.Cu'
r.via('FPGA_RDWR_B', 152.0, 102.6, 0.4, 0.2, 0.09); r.path('FPGA_RDWR_B', F, 0.1, [(151.6, 102.2), (152.0, 102.6)], 0.09)
r.path('FPGA_RDWR_B', I2, 0.1, [(152.0, 102.6), (151.6, 102.2), (150.75, 102.2)], 0.09)
r.path('FPGA_RDWR_B', B, 0.1, [(130.0, 102.0), (129.5, 102.5), (129.5, 103.5), (130.0, 104.0), (130.49, 104.0)], 0.09)
r.path('+3V3', B, 0.2, [(131.51, 104.0), (131.98, 104.0), (133.48, 105.5)], 0.127)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
