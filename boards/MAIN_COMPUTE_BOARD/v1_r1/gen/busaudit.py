import collections
import math
import re
import sys

import pcbnew

# busaudit.py <board>: per bus, how many vias and layers its nets use, how far they detour, and how much of
# their length runs beside another net of the same bus on the same layer
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
GROUPS = [('FMC_D', r'^FMC_D\d+$'), ('FMC_A', r'^FMC_A\d+$'), ('FMC_ctl', r'^FMC_N|^FMC_CLK'), ('ULPI', r'^ULPI_'), ('DDR_DQ', r'^DDR_DQ\d+$|^DDR_DM'), ('DDR_addr', r'^DDR_(A\d+|BA\d|RAS|CAS|WE|CKE|CS|ODT)'),
          ('ETH_rmii', r'^ETH_(TXD|RXD|TX_EN|CRS|REF|MD)'), ('BP', r'^BP_'), ('PMOD', r'^PMOD_'), ('IOX', r'^IOX_'), ('SFP_ctl', r'^SFP\d_(SDA|SCL|LOS|TX_|MOD|RS)'), ('LED', r'^LED\d'), ('MEZZ/LA', r'^(MEZZ|LA\d|VITA)'), ('QSPI/flash', r'^(QSPI|FLASH|FPGA_(CCLK|D\d|CS|MOSI|MISO))'), ('AUD', r'^AUD_'), ('SC/dbg', r'^(SC_|SWD|JTAG|TMS|TCK|TDI|TDO)')]
segs = collections.defaultdict(list)
nvia = collections.Counter()
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]
    if t.Type() == pcbnew.PCB_VIA_T:
        nvia[n] += 1
    elif t.GetClass() == 'PCB_TRACK':
        segs[n].append((t.GetLayer(), t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM))
pads = collections.defaultdict(list)
for p in b.GetPads():
    pads[p.GetNetname().split('/')[-1]].append((p.GetPosition().x / MM, p.GetPosition().y / MM))


def octile(a, c):
    dx, dy = abs(a[0] - c[0]), abs(a[1] - c[1])
    return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)


print('%-11s %4s %6s %6s %7s %7s %7s' % ('bus', 'nets', 'vias/n', 'layers', 'detour', 'beside', 'len mm'))
rows = []
for g, rx in GROUPS:
    nets = [n for n in segs if re.search(rx, n)]
    if len(nets) < 3:
        continue
    grid = collections.defaultdict(set)
    samples = {}
    for n in nets:
        sm = []
        for l, x0, y0, x1, y1 in segs[n]:
            L = math.hypot(x1 - x0, y1 - y0)
            k = max(1, int(L / 0.1))
            for i in range(k):
                x, y = x0 + (x1 - x0) * (i + .5) / k, y0 + (y1 - y0) * (i + .5) / k
                sm.append((l, x, y, L / k))
                grid[(l, int(x // 0.2), int(y // 0.2))].add(n)
        samples[n] = sm
    tot = bes = 0
    det = []
    for n in nets:
        for l, x, y, w in samples[n]:
            tot += w
            if any(grid.get((l, int(x // 0.2) + dx, int(y // 0.2) + dy), set()) - {n} for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                bes += w
        ps = pads[n]
        if len(ps) == 2:
            det.append(sum(math.hypot(s[3] - s[1], s[4] - s[2]) for s in segs[n]) / max(0.5, octile(ps[0], ps[1])))
    lay = collections.Counter(len({s[0] for s in segs[n]}) for n in nets)
    rows.append((g, len(nets), sum(nvia[n] for n in nets) / len(nets), sum(k * v for k, v in lay.items()) / len(nets), sum(det) / len(det) if det else 0, 100 * bes / tot, tot))
for r in rows:
    print('%-11s %4d %6.1f %6.1f %7.2f %6.0f%% %7.0f' % r)
