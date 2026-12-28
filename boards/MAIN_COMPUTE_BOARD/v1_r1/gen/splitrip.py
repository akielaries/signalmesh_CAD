import re
import sys
import pcbnew
# rip the digital signal nets for a re-route, keeping what lies under the two big bgas (their escape)
# usage: splitrip.py <board> <out nets file> [margin mm around the bga pad field]
PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
mm = pcbnew.ToMM
M = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6
PREF = ('FMC_', 'FPGA_', 'ETH_', 'BP_', 'PMOD', 'SFP0_', 'SFP1_', 'I2C1_', 'ULPI_', 'PG_', 'AUD_', 'OSC_', 'USBH_', 'IOX_',
        'SC_', 'MCU_', 'NRST', 'QSPI_', 'FDCAN1_', 'CONSOLE_', 'SWCLK', 'SWDIO', 'SWO', 'FFC_IO', 'SYSCLK_', '/STM32/BOOT0')
SKIP = ('ETH_AVDD', 'ETH_VDDCR')
boxes = []
for ref in ('U11', 'U100'):
    ps = [p.GetPosition() for p in b.FindFootprintByReference(ref).Pads()]
    boxes.append((mm(min(p.x for p in ps)) - M, mm(min(p.y for p in ps)) - M, mm(max(p.x for p in ps)) + M, mm(max(p.y for p in ps)) + M))


def inside(p):
    return any(x0 <= mm(p.x) <= x1 and y0 <= mm(p.y) <= y1 for x0, y0, x1, y1 in boxes)


nets, dead = set(), []
for t in b.Tracks():
    n = t.GetNetname()
    if t.GetNetClassName() not in ('Default', 'SE50') or n in SKIP or not n.startswith(PREF):
        continue
    nets.add(n)
    if t.GetClass() == 'PCB_VIA':
        keep = inside(t.GetPosition())
    else:
        keep = inside(t.GetStart()) and inside(t.GetEnd())
    if not keep:
        dead.append(t)
for n, net in b.GetNetsByName().items():
    n = str(n)
    if n.startswith(PREF) and n not in SKIP and net.GetNetClassName() in ('Default', 'SE50'):
        nets.add(n)
ln = sum(mm(t.GetLength()) for t in dead if t.GetClass() != 'PCB_VIA')
nv = sum(1 for t in dead if t.GetClass() == 'PCB_VIA')
for t in dead:
    b.Remove(t)
b.Save(PCB)
open(sys.argv[2], 'w').write('\n'.join(sorted(nets)) + '\n')
print('nets', len(nets), 'removed tracks', len(dead) - nv, 'mm', round(ln), 'vias', nv)
