import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# fmc on In2: A6-A8 re-landed just above the data rows, and five north nets (two ball rows, three round the
# north-east corner inside the courtyard) landed in the rows that opens
r = RT(sys.argv[1]); F, I2 = 'F.Cu', 'In2.Cu'
XS, XF = 149.9, 134.6
def fan(net, ball, via, d=0.4):
    r.via(net, via[0], via[1], d, 0.2, 0.09); r.path(net, F, 0.1 if d == 0.4 else 0.2, [ball, via], 0.09)
def chan(net, ys, xb, yc, entry):
    # straight west from the stm32 edge to the bend, 45 degrees to the channel row, then the fpga entry
    d = abs(ys - yc)
    r.path(net, I2, 0.127, [(XS, ys), (xb, ys), (xb - d, yc), (134.5 if entry[0][0] < 134.6 and abs(entry[0][1] - yc) > 0.01 else XF, yc)], 0.127)
    r.path(net, I2, 0.1, [(134.5 if abs(entry[0][1] - yc) > 0.01 else XF, yc)] + entry, 0.09)
# stm32 side
fan('FMC_D30', (161.2, 93.4), (161.6, 93.0)); fan('FMC_D28', (164.4, 93.4), (164.8, 93.0))
fan('FMC_NBL3', (164.4, 94.2), (164.8, 93.8)); fan('FMC_NBL2', (164.4, 95.0), (164.8, 94.6))
r.path('FMC_D30', I2, 0.1, [(161.6, 93.0), (161.2, 92.6), (XS, 92.6)], 0.09)
r.path('FMC_D31', I2, 0.1, [(160.8, 93.8), (160.4, 93.4), (XS, 93.4)], 0.09)
r.path('FMC_D28', I2, 0.1, [(164.8, 93.0), (165.3, 92.5), (165.3, 91.85), (XS, 91.85)], 0.09)
r.path('FMC_NBL3', I2, 0.1, [(164.8, 93.8), (165.5, 93.8), (165.5, 91.66), (160.7, 91.66), (160.59, 91.55), (XS, 91.55)], 0.09)
r.path('FMC_NBL2', I2, 0.1, [(164.8, 94.6), (165.7, 94.6), (165.7, 91.47), (161.0, 91.47), (160.78, 91.25), (XS, 91.25)], 0.09)
# fpga side fan-outs
for net, ball, via in (('FMC_NBL2', (127.5, 85.5), (128.0, 85.0)), ('FMC_NBL3', (127.5, 89.5), (128.0, 89.0)), ('FMC_D28', (129.5, 90.5), (130.0, 90.0)),
                       ('FMC_D30', (127.5, 90.5), (128.0, 90.0)), ('FMC_D31', (126.5, 90.5), (127.0, 91.0)), ('FMC_A6', (128.5, 91.5), (129.0, 91.0)),
                       ('FMC_A7', (130.5, 92.5), (131.0, 93.0)), ('FMC_A8', (129.5, 93.5), (130.0, 94.0))):
    fan(net, ball, via, 0.45)
chan('FMC_NBL2', 91.25, 147.9, 85.5, [(128.5, 85.5), (128.0, 85.0)])
chan('FMC_NBL3', 91.55, 147.8, 89.2, [(134.3, 89.4), (128.4, 89.4), (128.0, 89.0)])
chan('FMC_D28', 91.85, 147.7, 89.8, [(134.3, 89.6), (130.4, 89.6), (130.0, 90.0)])
chan('FMC_D30', 92.6, 148.05, 90.2, [(134.3, 90.4), (128.4, 90.4), (128.0, 90.0)])
chan('FMC_D31', 93.4, 148.45, 90.8, [(134.3, 90.6), (127.4, 90.6), (127.0, 91.0)])
chan('FMC_A6', 96.6, 149.4, 91.5, [(129.5, 91.5), (129.0, 91.0)])
chan('FMC_A7', 97.4, 149.4, 92.5, [(131.5, 92.5), (131.0, 93.0)])
chan('FMC_A8', 98.2, 149.4, 93.5, [(130.5, 93.5), (130.0, 94.0)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
r.save(sys.argv[2])
