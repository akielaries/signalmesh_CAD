import json
import math
import os
import re
import sys

import pcbnew

# prepare the stm32 <-> fpga buses for hand routing: (1) every net of the fmc bus, ulpi, qspi and the other
# stm32 <-> fpga links loses its routing except the dogbones (ball stub + via within FAN mm of a same-net ball
# of U11 / U100); (2) the new fpga ball order (busplan.py) is applied: each swapped fpga ball, and the dogbone
# copper on it, takes its new net. usage: busprep.py <board> <old fmc_swap.json> <new fmc_swap.json>
PCB, OLD, NEW = sys.argv[1:4]
MM = 1e6
FAN = 0.95
b = pcbnew.LoadBoard(PCB)
u11 = b.FindFootprintByReference('U11')
u100 = b.FindFootprintByReference('U100')
s_nets = {u11.Pads()[k].GetNetname() for k in range(len(u11.Pads()))}
f_nets = {u100.Pads()[k].GetNetname() for k in range(len(u100.Pads()))}
zs = b.Zones()
planes = {zs[i].GetNetname() for i in range(len(zs)) if not zs[i].GetIsRuleArea()} | {'GND'}
BUS = {n for n in (s_nets | f_nets) if re.match(r'^(FMC_|ULPI_|QSPI_)', n)} | \
      {n for n in s_nets & f_nets if n and n not in planes and not n.startswith('unconnected')}
balls = {}
for f in (u11, u100):
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        balls.setdefault(p.GetNetname(), []).append((p.GetPosition().x / MM, p.GetPosition().y / MM, f.GetReference()))
near = lambda n, x, y: any(math.hypot(x - bx, y - by) <= FAN for bx, by, _ in balls.get(n, ()))
GRAVE = []
ts = b.Tracks()
kill = []
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if n not in BUS:
        continue
    if t.GetClass() == 'PCB_VIA':
        ok = near(n, t.GetPosition().x / MM, t.GetPosition().y / MM)
    else:
        ok = near(n, t.GetStart().x / MM, t.GetStart().y / MM) and near(n, t.GetEnd().x / MM, t.GetEnd().y / MM)
    if not ok:
        kill.append(t)
mm = sum(t.GetLength() for t in kill if t.GetClass() != 'PCB_VIA') / MM
for t in kill:
    b.Remove(t)
GRAVE.extend(kill)
# (2) new fpga order: nominal ball name -> net, old and new
old, new = json.load(open(OLD)), json.load(open(NEW))
carry_old = lambda nom: old.get(nom, nom)
carry_new = lambda nom: new.get(nom, nom)
moves = {}       # net on an fpga ball now -> net it should carry
for nom in set(old) | set(new):
    a, z = carry_old(nom), carry_new(nom)
    if a != z:
        moves[a] = z
pads = {}
for k in range(len(u100.Pads())):
    p = u100.Pads()[k]
    if p.GetNetname() in moves:
        pads[p.GetNetname()] = p
assert len(pads) == len(moves), (len(pads), len(moves))
# renet the fpga dogbone copper first (by position, before the pad nets change)
ts = b.Tracks()
renet = 0
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if n not in pads:
        continue
    px, py = pads[n].GetPosition().x / MM, pads[n].GetPosition().y / MM
    pts = [(t.GetPosition().x / MM, t.GetPosition().y / MM)] if t.GetClass() == 'PCB_VIA' else \
          [(t.GetStart().x / MM, t.GetStart().y / MM), (t.GetEnd().x / MM, t.GetEnd().y / MM)]
    if all(math.hypot(x - px, y - py) <= FAN for x, y in pts):
        t.SetNet(b.FindNet(moves[n]))
        renet += 1
for n, p in pads.items():
    p.SetNet(b.FindNet(moves[n]))
b.Save(PCB)
print('bus nets stripped: %d nets, %d items (%.0f mm of track); dogbones kept' % (len(BUS), len(kill), mm))
print('fpga balls re-ordered: %d (dogbone items renamed %d)' % (len(moves), renet))
