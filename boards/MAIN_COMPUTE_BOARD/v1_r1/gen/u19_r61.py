import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
r = RT(sys.argv[1]); B = 'B.Cu'
r.path('QSPI_NCS', B, 0.127, [(157.3, 108.64), (157.3, 109.39)])
r.path('+3V3', B, 0.25, [(157.3, 110.41), (157.3, 111.2)]); r.via('+3V3', 157.3, 111.2)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:30]))
r.save(sys.argv[2])
