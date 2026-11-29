import json
import math
import os
import sys

import numpy as np
import pcbnew
from scipy.optimize import linear_sum_assignment

# fmc bus ordering for clean, side-by-side bundles. the fpga end is flexible, so within each swappable set
# (fmcswap.py's sets) every net gets the fpga ball that lines it up with the point where its stm32 ball has
# to leave the package: west-half balls leave straight west, east-half balls wrap round the north or south
# edge (the further east, the further out they run). a minimum-total straight assignment to those exit
# points has no crossings, so each bundle leaves both chips in the same order.
# writes the new fmc_swap mapping (nominal fpga net -> net it carries) to <out.json> and prints a report.
# usage: busplan.py <board> <out.json>
PCB, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
SETS = [['FMC_D%d' % i for i in range(16, 32)], ['FMC_A%d' % i for i in range(19)],
        ['FMC_NOE', 'FMC_NWE', 'FMC_NE1', 'FMC_NWAIT', 'FMC_NBL0', 'FMC_NBL1', 'FMC_NBL2', 'FMC_NBL3']]
b = pcbnew.LoadBoard(PCB)
u = b.FindFootprintByReference('U11')
f = b.FindFootprintByReference('U100')
cx, cy = u.GetPosition().x / 1e6, u.GetPosition().y / 1e6
fx = f.GetPosition().x / 1e6
west = fx < cx
H = 7.2     # half size of the stm32 ball field plus a little
sp, fp = {}, {}
for k in range(len(u.Pads())):
    p = u.Pads()[k]
    sp[p.GetNetname()] = (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)
for k in range(len(f.Pads())):
    p = f.Pads()[k]
    fp[p.GetNetname()] = (p.GetPosition().x / 1e6, p.GetPosition().y / 1e6)


def exit_point(x, y):
    dx = (x - cx) if west else (cx - x)       # >0: on the side away from the fpga
    if dx <= 0:
        return (cx - H if west else cx + H, y)
    # wraps round the nearer of north / south; deeper (further from the fpga) runs further out
    ey = cy - H - dx if y < cy else cy + H + dx
    return (cx - H if west else cx + H, ey)


cur = json.load(open(os.path.join(HERE, 'fmc_swap.json')))
inv = {v: k for k, v in cur.items()}          # net carried -> nominal ball name
new = {}
report = []
for s in SETS:
    nets = [n for n in s if n in sp and n in fp]
    balls = [fp[n] for n in nets]              # the set's fpga balls as they are now
    exits = [exit_point(*sp[n]) for n in nets]
    cost = np.array([[math.hypot(bx - ex, by - ey) for (ex, ey) in exits] for (bx, by) in balls])
    r, c = linear_sum_assignment(cost)
    moved = 0
    for i, j in zip(r, c):
        ball_net_now = nets[i]                 # the net on that fpga ball today
        nominal = inv.get(ball_net_now, ball_net_now)
        new[nominal] = nets[j]
        moved += nets[i] != nets[j]
    before = sum(cost[i, i] for i in range(len(nets)))
    report.append('%s..%s: %d nets, %d move; exit-point length %.0f -> %.0f mm' % (s[0], s[-1], len(nets), moved, before, cost[r, c].sum()))
for k, v in cur.items():
    new.setdefault(k, v)
new = {k: v for k, v in new.items() if k != v}
json.dump(new, open(OUT, 'w'), indent=1, sort_keys=True)
print('\n'.join(report))
print('new mapping: %d nominal balls carry another net (was %d)' % (len(new), len(cur)))
