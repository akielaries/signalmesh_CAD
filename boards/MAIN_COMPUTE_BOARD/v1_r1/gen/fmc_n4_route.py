import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc nbl0 on In5 ball row 96.6 (the last free row across the package), landing on M22; bp_rs485_tx gives up M22 for H22
r = RT(sys.argv[1]); F, I5 = 'F.Cu', 'In5.Cu'
r.path('FMC_NBL0', I5, 0.1, [(163.2, 94.6), (163.6, 95.0), (163.6, 96.4), (163.4, 96.6), (149.9, 96.6)], 0.09)
r.path('FMC_NBL0', I5, 0.127, [(149.9, 96.6), (149.4, 96.6), (145.3, 92.5), (134.6, 92.5)], 0.127)
r.path('FMC_NBL0', I5, 0.1, [(134.6, 92.5), (133.5, 92.5), (133.0, 92.0)], 0.09)
r.via('FMC_NBL0', 133.0, 92.0, 0.45, 0.2, 0.09); r.path('FMC_NBL0', F, 0.2, [(132.5, 92.5), (133.0, 92.0)], 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
