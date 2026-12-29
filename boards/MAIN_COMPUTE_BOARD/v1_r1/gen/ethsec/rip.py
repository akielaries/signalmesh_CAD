import sys, pcbnew
# switch section redo, step 1: lift the copper that the new layout replaces
src, dst = sys.argv[1:3]
b = pcbnew.LoadBoard(src)
WHOLE = ['ETH2_CT_RX', 'ETH2_CT_TX', 'ETH2_RXN', 'ETH2_RXP', 'ETH2_TXN', 'ETH2_TXP', 'ETH_A1V8', 'ETH_ISET', 'ETH_AVDD', 'ETH_VDDCR',
         'BP_ETH_CT_RX', 'BP_ETH_CT_TX', 'BP_ETH_RXN', 'BP_ETH_RXP', 'BP_ETH_TXN', 'BP_ETH_TXP']
# net -> (x0, y0, x1, y1, layers or None): lift items with an end inside the box
PART = {'BP_CANH': (174.5, 71.5, 187.5, 81.0, ('B.Cu',)), 'BP_CANL': (174.5, 71.5, 187.5, 81.0, ('B.Cu',)),
        'FDCAN1_TX': (172.0, 78.0, 178.5, 92.5, None), 'FDCAN1_RX': (176.5, 81.6, 178.5, 84.0, None),
        'LED12': (181.0, 74.5, 183.0, 76.5, None), '+12V': (181.2, 72.3, 187.9, 76.6, None),
        'ETH_TX_EN': (176.5, 69.0, 186.0, 92.0, None), 'ETH_NRST': (186.6, 75.5, 190.0, 78.4, ('B.Cu',)),
        '+3V3': (190.5, 75.5, 191.7, 76.6, None)}
P1 = ('ETH_TXP', 'ETH_TXN', 'ETH_RXP', 'ETH_RXN')
rm = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]
    s, e = t.GetStart(), t.GetEnd()
    pts = [(s.x / 1e6, s.y / 1e6), (e.x / 1e6, e.y / 1e6)]
    via = t.GetClass() == 'PCB_VIA'
    ln = None if via else t.GetLayerName()
    if n in WHOLE:
        rm.append(t)
    elif n in PART:
        x0, y0, x1, y1, ls = PART[n]
        if any(x0 < x < x1 and y0 < y < y1 for x, y in pts) and (ls is None or (not via and ln in ls)):
            rm.append(t)
    elif n in P1:
        if all(180.9 < x < 190.3 and 69.0 < y < 80.0 for x, y in pts) and min(x for x, y in pts) < 189.9:
            if not (ln == 'In5.Cu' and 'RX' in n) or min(x for x, y in pts) >= 184.05:
                rm.append(t)
    elif n == 'GND' and (via or ln == 'B.Cu') and any((176.6 < x < 188.0 and 73.45 < y < 80.7) or (188.9 < x < 190.0 and 79.0 < y < 86.0) or (174.9 < x < 175.8 and 83.3 < y < 83.5) for x, y in pts):
        # ground stubs of the parts that move; the pin 10 via stays
        if not all(abs(x - 178.75) < 0.03 for x, y in pts):
            rm.append(t)
print('lifted', len(rm))
for t in rm:
    b.Remove(t)
b.Save(dst)
