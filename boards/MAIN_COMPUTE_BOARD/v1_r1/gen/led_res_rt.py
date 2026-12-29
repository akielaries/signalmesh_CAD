import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
r = RT(sys.argv[1]); F = 'F.Cu'
r.path('MCU_LED0_LED', F, 0.2, [(150.79, 115.11), (150.79, 116.4)])
r.path('MCU_LED1_LED', F, 0.2, [(154.1, 115.11), (154.1, 116.09), (153.79, 116.4)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:20]))
r.save(sys.argv[2])
