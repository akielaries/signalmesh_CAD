import json
import math
import re
import shutil
import subprocess
import sys

import pcbnew

# close short open connections with a hand-style 0/45/90 jog: for each open item pair of the named nets, try
# a few two-segment paths (straight, 45 then straight, straight then 45) on each routing layer the two ends
# share, adding a via at an end that is not on that layer. every candidate is checked with the real drc and
# kept only if it closes the gap with no new violation on that net. usage:
# gapfix.py <board> <work dir with project + schematics> <width> <net> [net ...]
PCB, WD, W = sys.argv[1], sys.argv[2], float(sys.argv[3])
NETS = sys.argv[4:]
MM = 1e6
LAYERS = ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu']
PRO = WD + '/MAIN_COMPUTE_BOARD.kicad_pro'
shutil.copy(PCB, WD + '/MAIN_COMPUTE_BOARD.kicad_pcb')
shutil.copy(PRO, WD + '/keep.kicad_pro')


def drc():
    shutil.copy(WD + '/keep.kicad_pro', PRO)
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--schematic-parity', '--all-track-errors', '--format', 'json',
                    '-o', WD + '/g.json', WD + '/MAIN_COMPUTE_BOARD.kicad_pcb'], capture_output=True)
    return json.load(open(WD + '/g.json'))


def sig(x):
    return (x['type'], tuple(sorted(i['description'][:60] for i in x['items'])))


def opens(d, n):
    return [u for u in d['unconnected_items'] if '[%s]' % n in u['items'][0]['description']]


def item_layers(desc):
    if desc.startswith('Via') or ' F.Cu - B.Cu' in desc or desc.startswith('PTH'):
        return set(LAYERS), True
    m = re.search(r' on (\S+\.Cu)', desc)
    return ({m.group(1)} if m else set()), False


def paths(a, b):
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    d = min(abs(dx), abs(dy))
    out = []
    if abs(dx) < 1e-6 or abs(dy) < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6:
        out.append([a, b])
    out.append([a, (x0 + sx * d, y0 + sy * d), b])
    out.append([a, (x1 - sx * d, y1 - sy * d), b])
    out.append([a, (x0, y1 - sy * abs(dx)) if abs(dy) > abs(dx) else (x1 - sx * abs(dy), y0), b])
    out.append([a, (x1, y0), b])
    out.append([a, (x0, y1), b])
    return out


base = drc()
kept = []
for n in NETS:
    for u in opens(base, n):
        A, B = u['items']
        pa, pb = (A['pos']['x'], A['pos']['y']), (B['pos']['x'], B['pos']['y'])
        la, va = item_layers(A['description'])
        lb, vb = item_layers(B['description'])
        done = False
        for ly in LAYERS:
            if done:
                break
            needv = [p for p, l in ((pa, la), (pb, lb)) if ly not in l]
            for path in paths(pa, pb):
                b = pcbnew.LoadBoard(WD + '/MAIN_COMPUTE_BOARD.kicad_pcb')
                net = b.FindNet(n) or [b.FindNet(k) for k in b.GetNetInfo().NetsByName().keys() if str(k).split('/')[-1] == n][0]
                lid = b.GetLayerID(ly)
                for (xa, ya), (xb, yb) in zip(path, path[1:]):
                    if math.hypot(xb - xa, yb - ya) < 1e-4:
                        continue
                    t = pcbnew.PCB_TRACK(b)
                    t.SetStart(pcbnew.VECTOR2I(int(round(xa * MM)), int(round(ya * MM))))
                    t.SetEnd(pcbnew.VECTOR2I(int(round(xb * MM)), int(round(yb * MM))))
                    t.SetWidth(int(W * MM))
                    t.SetLayer(lid)
                    t.SetNet(net)
                    b.Add(t)
                for (x, y) in needv:
                    v = pcbnew.PCB_VIA(b)
                    v.SetPosition(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
                    v.SetWidth(int(0.45 * MM))
                    v.SetDrill(int(0.2 * MM))
                    v.SetNet(net)
                    b.Add(v)
                b.Save(WD + '/try.kicad_pcb')
                shutil.copy(WD + '/MAIN_COMPUTE_BOARD.kicad_pcb', WD + '/prev.kicad_pcb')
                shutil.copy(WD + '/try.kicad_pcb', WD + '/MAIN_COMPUTE_BOARD.kicad_pcb')
                d = drc()
                old = {}
                for x in base['violations']:
                    old[sig(x)] = old.get(sig(x), 0) + 1
                new = []
                for x in d['violations']:
                    s = sig(x)
                    if old.get(s, 0):
                        old[s] -= 1
                    elif x['type'] not in ('silk_over_copper', 'silk_overlap'):
                        new.append(x['type'])
                if not new and len(d['unconnected_items']) < len(base['unconnected_items']):
                    base = d
                    kept.append((n, ly, path))
                    done = True
                    print('KEEP %s %s %s' % (n, ly, path), flush=True)
                    break
                shutil.copy(WD + '/prev.kicad_pcb', WD + '/MAIN_COMPUTE_BOARD.kicad_pcb')
        if not done:
            print('no fit %s %s -> %s' % (n, pa, pb), flush=True)
shutil.copy(WD + '/MAIN_COMPUTE_BOARD.kicad_pcb', PCB)
print('kept %d, open now %d' % (len(kept), len(base['unconnected_items'])))
