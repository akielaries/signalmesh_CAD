import sys, pcbnew
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT, mm
r = RT(sys.argv[1]); B, F, I5 = 'B.Cu', 'F.Cu', 'In5.Cu'
r.path('VCAP', B, 0.25, [(164.35, 97.72), (166.62, 97.72)])
r.path('VCAP', B, 0.2, [(162.28, 105.4), (162.28, 105.85), (162.78, 106.35), (166.62, 106.35)])
for x, y, vy in ((168.18, 97.72, 96.6), (168.18, 106.35, 105.2)):
    r.path('GND', B, 0.25, [(x, y), (x, vy)]); r.via('GND', x, vy)
r.path('VCAP', I5, 0.1, [(152.15, 101.42), (162.0, 101.42), (162.0, 105.12), (162.28, 105.4)], 0.09)
r.path('VCAP', B, 0.25, [(166.62, 97.72), (166.62, 106.35)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:30]))
r.save(sys.argv[2])
