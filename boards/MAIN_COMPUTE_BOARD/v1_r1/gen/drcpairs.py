import json
import os
import re
import subprocess
import sys
import time

import pcbnew

import negroute3d
import proute
import pslib
import rlib

# route exactly the connections kicad's drc reports as missing: each unconnected_items entry names the two
# nearest copper pieces of one net that should join. both ends become a leg of the 3d negotiated router:
# a via end may change layer, a pad or track end is pinned to its layer. power and plane nets get wide
# tracks, everything else 0.127 mm. usage: drcpairs.py <board> [regex of nets to include]
PCB = sys.argv[1]
PAT = re.compile(sys.argv[2]) if len(sys.argv) > 2 else re.compile('.')
RPT = PCB + '.pairs.json'
t0 = time.time()
subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--refill-zones', '-o', RPT, PCB],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
d = json.load(open(RPT))
os.remove(RPT)
# other boards: ESC_REFS (bga refs with reduced escape clearance, may be empty), SOFT_POURS (net:layer pours
# that tracks may cross, e.g. full-board ground pours), ROUTE_LAYERS, SIG_W / SIG_CLR / PWR_W
_esc = [x for x in os.environ.get('ESC_REFS', 'U11,U100,U21').split(',') if x]
_soft = tuple(tuple(x.split(':')) for x in os.environ.get('SOFT_POURS', '+12V:B.Cu').split(',') if x)
r = pslib.Router(PCB, _esc, soft_pours=_soft)
r.clr = float(os.environ.get('SIG_CLR', '0.127'))
bd = r.bd
POWER = re.compile(r'^(\+|-|/POWER/|ETH_AVDD|ETH_VDDCR|VCCADC|GNDADC|VREF|VBUS|VTT|GND$|VADJ$|/MCU_IO/ULPI_1V8)')

# nets reserved for hand routing (gen/bus_nets.txt, one per line): never routed, ripped or cut here
_BF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bus_nets.txt')
RESERVED = set(open(_BF).read().split()) if os.path.exists(_BF) and os.environ.get('USE_RESERVED', '1') == '1' else set()
legs = []
for v in d.get('unconnected_items', []) + [x for x in d.get('violations', []) if x.get('type') == 'unconnected_items']:
    its = v.get('items', [])
    if len(its) != 2:
        continue
    m = re.search(r'\[([^\]]+)\]', its[0]['description'])
    if not m or not PAT.search(m.group(1)):
        continue
    net = m.group(1)
    if net in RESERVED:
        continue
    if os.environ.get('BOX'):
        bx = [float(v) for v in os.environ['BOX'].split(',')]
        if not all(bx[0] <= it['pos']['x'] <= bx[2] and bx[1] <= it['pos']['y'] <= bx[3] for it in its):
            continue
    ends = []
    for it in its:
        p = (it['pos']['x'], it['pos']['y'])
        desc = it['description']
        lm = re.search(r' on ([FB]\.Cu|In\d\.Cu)\b', desc)
        if desc.startswith('Via') or desc.startswith('PTH') or 'F.Cu - B.Cu' in desc or not lm:
            ends.append((p, None))
        else:
            ends.append((p, lm.group(1)))
    leg = {'net': net, 'a': ends[0][0], 'b': ends[1][0]}
    if ends[0][1] in rlib.LAYERS:
        leg['la'] = ends[0][1]
    if ends[1][1] in rlib.LAYERS:
        leg['lb'] = ends[1][1]
    legs.append(leg)
print('missing connections from drc: %d (%.0fs)' % (len(legs), time.time() - t0), flush=True)
_eb = bd.b.GetBoardEdgesBoundingBox()
# routing window stays 0.5 mm inside the board outline (the compute board keeps its tuned limits)
if bd.b.FindFootprintByReference('U100') is not None and bd.b.FindFootprintByReference('U11') is not None:
    # WIN_X1 widens the window to the right for nets that end on the backplane connector pins
    _ex0, _ey0, _ex1, _ey1 = 50.5, 53.6, float(os.environ.get('WIN_X1', '190.6')), 146.9
else:
    _ex0, _ey0, _ex1, _ey1 = _eb.GetLeft() / 1e6 + 0.5, _eb.GetTop() / 1e6 + 0.5, _eb.GetRight() / 1e6 - 0.5, _eb.GetBottom() / 1e6 - 0.5
LAYERS = tuple(os.environ.get('ROUTE_LAYERS', 'In2.Cu,In5.Cu,B.Cu,F.Cu').split(','))
DDR = re.compile(r'^(DDR_|/DDR3/)')
# differential halves (vita la, transceivers, usb, ethernet mdi): 0.1 mm satisfies the diff100 width rule on
# both inner (0.089-0.10) and outer (0.095-0.105) layers; halves are routed loosely coupled
DIFF = re.compile(r'^(MEZZ_|GTP|/FPGA_GTP)|SFP\d_(TD|RD)|USB.*_[PN]$|ETH_(TX|RX)[PN]$|^/MCU_IO/ETH_(TX|RX)[PN]$')
grp = lambda net: 'power' if POWER.search(net) else 'ddr' if DDR.search(net) else 'diff' if DIFF.search(net) else 'signal'
_sw, _sc, _pw = float(os.environ.get('SIG_W', '0.127')), float(os.environ.get('SIG_CLR', '0.127')), float(os.environ.get('PWR_W', '0.25'))
for group, wd, clr in (('power', _pw, max(0.15, _sc)), ('ddr', 0.127, 0.15), ('diff', 0.1, 0.15), ('signal', _sw, _sc)):
    allg = [l for l in legs if grp(l['net']) == group]
    if not allg:
        continue
    # chunks of nearby connections (sorted by midpoint), saved after each one: a big batch never converges
    # and a time limit would otherwise lose everything
    allg.sort(key=lambda l: (round((l['a'][1] + l['b'][1]) / 20), (l['a'][0] + l['b'][0]) / 2))
    CH = int(os.environ.get('CHUNK', '40'))
    done = 0
    for c0 in range(0, len(allg), CH):
        gl = allg[c0:c0 + CH]
        ax = [l['a'][0] for l in gl] + [l['b'][0] for l in gl]
        ay = [l['a'][1] for l in gl] + [l['b'][1] for l in gl]
        # WIN_PAD widens the search window so long nets can go around a congested area
        _wp = float(os.environ.get('WIN_PAD', '6'))
        win = (max(_ex0, min(ax) - _wp), max(_ey0, min(ay) - _wp), min(_ex1, max(ax) + _wp), min(_ey1, max(ay) + _wp))
        # VIA_COST / LAYER_COST ("In2.Cu:1,F.Cu:1.6,...") steer towards fewer layer changes and the inner layers
        lc = {ly: 1.0 for ly in LAYERS}
        for kv in filter(None, os.environ.get('LAYER_COST', '').split(',')):
            k, v = kv.split(':')
            lc[k] = float(v)
        left = negroute3d.negotiate3d(bd, gl, win, {ly: wd for ly in LAYERS}, lc, via_cost=float(os.environ.get('VIA_COST', '2.0')),
                                      iters=int(os.environ.get('NEG_ITERS', '20')), clr=clr, margin=float(os.environ.get('MARGIN', '6')),
                                      log=lambda s: print(s, flush=True))
        done += len(gl) - len(left)
        bd.save()
        print('%s chunk %d: %d of %d routed' % (group, c0 // CH + 1, len(gl) - len(left), len(gl)), flush=True)
    print('%s: %d of %d connections routed' % (group, done, len(allg)), flush=True)
bd.save()
