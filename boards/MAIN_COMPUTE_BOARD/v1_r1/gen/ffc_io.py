import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# ffc_io0-7: fpga top row straight to J20 on the front, one level per net so the east shift never crosses
r = RT(sys.argv[1]); F = 'F.Cu'; W, C, K = 0.1, 0.09, 0.15
NETS = (  # net, start points from the ball, pin x, level y
    ('FFC_IO0', [(131.5, 81.5)], 132.75, 80.5), ('FFC_IO1', [(130.5, 81.5)], 132.25, 80.25),
    ('FFC_IO2', [(129.5, 81.5), (130.0, 81.0)], 131.25, 80.0), ('FFC_IO3', [(128.5, 81.5)], 130.75, 79.75),
    ('FFC_IO4', [(126.5, 81.5)], 129.75, 79.5), ('FFC_IO5', [(125.5, 81.5), (125.0, 81.0)], 129.25, 79.25),
    ('FFC_IO6', [(124.5, 81.5)], 128.25, 79.0), ('FFC_IO7', [(123.5, 81.5)], 127.75, 78.74))
for net, st, xt, yl in NETS:
    xb = st[-1][0]
    r.path(net, F, W, st + [(xb, yl + K), (xb + K, yl), (xt - K, yl), (xt, yl - K), (xt, 76.85)], C)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:30]))
r.save(sys.argv[2])
