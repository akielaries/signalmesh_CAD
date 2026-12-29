import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# qspi_clk: short In2 hop east along ball row 95.0, then one B.Cu column (x 161.2) beside the other qspi lanes to the flash
r = RT(sys.argv[1]); I2, B = 'In2.Cu', 'B.Cu'
r.via('QSPI_CLK', 160.8, 96.2, 0.4, 0.2, 0.09)
r.path('QSPI_CLK', I2, 0.1, [(156.0, 93.8), (156.4, 94.2), (156.4, 94.8), (156.6, 95.0), (160.2, 95.0), (160.4, 95.2), (160.4, 95.8), (160.8, 96.2)], 0.09)
r.path('QSPI_CLK', B, 0.1, [(160.8, 96.2), (161.2, 96.6), (161.2, 107.0)], 0.09)
r.path('QSPI_CLK', B, 0.13, [(161.2, 107.0), (161.2, 108.25), (162.5, 109.55)], 0.127)
r.path('QSPI_NCS', B, 0.13, [(161.5, 109.55), (161.5, 110.29)], 0.127)
r.path('+3V3', B, 0.2, [(161.56, 111.31), (161.78, 111.53), (162.52, 111.53)], 0.127)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
