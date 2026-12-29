import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc north group on In5: one ball row per net straight west under the stm32, shared bend at x 149.4, one fpga row per net
r = RT(sys.argv[1]); F, I5 = 'F.Cu', 'In5.Cu'
XS, XB, XF = 149.9, 149.4, 134.6
def lane(net, stm, ys, yf, fpga):
    d = abs(ys - yf); s = -1 if yf < ys else 1
    r.path(net, I5, 0.1, stm + [(XS, ys)], 0.09)
    r.path(net, I5, 0.127, [(XS, ys), (XB, ys), (XB - d, yf), (XF, yf)], 0.127)
    r.path(net, I5, 0.1, [(XF, yf)] + fpga, 0.09)
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
fan('FMC_A2', (159.6, 92.6), (159.2, 92.2)); fan('FMC_D29', (163.6, 94.2), (163.2, 93.8))
fan('FMC_D2', (162.0, 102.2), (162.4, 101.8)); fan('FMC_D3', (161.2, 101.4), (160.8, 101.0))
fan('FMC_D29', (131.5, 89.5), (132.0, 89.0), 0.45); fan('FMC_A1', (131.5, 90.5), (132.0, 90.0), 0.45)
fan('FMC_A0', (131.5, 91.5), (132.0, 91.0), 0.45); fan('FMC_A4', (130.5, 91.5), (131.0, 91.0), 0.45)
fan('FMC_D2', (131.5, 94.5), (131.0, 95.0), 0.45); fan('FMC_D3', (131.5, 95.5), (132.0, 95.0), 0.45)
lane('FMC_A2', [(159.2, 92.2), (158.8, 92.6)], 92.6, 87.5, [(128.5, 87.5), (128.0, 87.0)])
lane('FMC_D29', [(163.2, 93.8), (162.8, 93.4)], 93.4, 88.5, [(132.5, 88.5), (132.0, 89.0)])
lane('FMC_A1', [(160.0, 93.8), (159.6, 94.2)], 94.2, 89.5, [(132.5, 89.5), (132.0, 90.0)])
lane('FMC_A0', [(160.0, 94.6), (159.6, 95.0)], 95.0, 90.5, [(132.5, 90.5), (132.0, 91.0)])
lane('FMC_A4', [(158.4, 95.4), (158.0, 95.8)], 95.8, 91.5, [(131.5, 91.5), (131.0, 91.0)])
# d2 and d3 come up in5 columns from the east side, then share fpga row 94.5 (two tracks) to the fixed selectmap balls
r.path('FMC_D2', I5, 0.1, [(162.4, 101.8), (162.8, 101.4), (162.8, 97.4), (XS, 97.4)], 0.09)
r.path('FMC_D2', I5, 0.127, [(XS, 97.4), (XB, 97.4), (146.2, 94.2), (134.5, 94.2)], 0.127)
r.path('FMC_D2', I5, 0.1, [(134.5, 94.2), (134.3, 94.4), (131.6, 94.4), (131.0, 95.0)], 0.09)
r.path('FMC_D3', I5, 0.1, [(160.8, 101.0), (160.4, 100.6), (160.4, 98.2), (XS, 98.2)], 0.09)
r.path('FMC_D3', I5, 0.127, [(XS, 98.2), (XB, 98.2), (146.0, 94.8), (134.5, 94.8)], 0.127)
r.path('FMC_D3', I5, 0.1, [(134.5, 94.8), (134.3, 94.6), (132.4, 94.6), (132.0, 95.0)], 0.09)
# d7 again, one row lower
r.path('FMC_D7', I5, 0.127, [(XB, 99.0), (146.9, 96.5), (XF, 96.5)], 0.127); r.path('FMC_D7', I5, 0.1, [(XF, 96.5), (130.5, 96.5), (130.0, 96.0)], 0.09)
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
