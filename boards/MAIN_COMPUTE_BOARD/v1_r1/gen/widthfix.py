import json
import os
import subprocess
import sys

import pcbnew

# width pass for the 50 ohm single-ended classes (SE50: fmc, ulpi, qspi, rmii, clocks; DDR: dq/dm/addr/cmd):
# every segment out on the open board becomes 0.127 mm; inside the bga escape areas (U100 / U21 / U11
# courtyards and the STM32_ESC / FPGA_ESC rule areas) segments keep their neck-down unless wider than
# 0.127, which come down to 0.127. narrowing is always safe; any widened segment that then breaks a drc
# rule goes back to its old width. differential pairs and power are not touched.
# usage: widthfix.py <board>
PCB = sys.argv[1]
MM = 1e6
W = int(0.127 * MM)
b = pcbnew.LoadBoard(PCB)
zs = b.Zones()
esc = [zs[i].Outline() for i in range(len(zs)) if zs[i].GetIsRuleArea() and zs[i].GetZoneName() in ('STM32_ESC', 'FPGA_ESC')]
crt = []
for r in ('U100', 'U21', 'U11'):
    f = b.FindFootprintByReference(r)
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if c.OutlineCount():
        crt.append(c)
inside = lambda p: any(c.Contains(p) for c in crt) or any(o.Contains(p) for o in esc)


def cls(t):
    try:
        return t.GetNet().GetNetClassName()
    except Exception:
        return ''


ts = b.Tracks()
widened, narrowed = {}, 0
for i in range(len(ts)):
    t = ts[i]
    if t.GetClass() != 'PCB_TRACK' or t.IsLocked():
        continue
    c = cls(t)
    if not any(k in c.split(',') for k in ('SE50', 'DDR')) or 'DIFF100' in c:
        continue
    w = t.GetWidth()
    esc_seg = inside(t.GetStart()) and inside(t.GetEnd())
    if w > W:
        t.SetWidth(W)
        narrowed += 1
    elif w < W and not esc_seg:
        widened[t.m_Uuid.AsString()] = w
        t.SetWidth(W)
# drc applies the 0.09 mm escape clearance to any segment that merely touches a bga area, so it can pass a
# widened segment that sits too close to its neighbours outside the area. measure the real gap to other
# nets' copper and keep a widening only if it still clears the net class clearance (SE50 0.127, DDR 0.15)
import math
items = [ts[i] for i in range(len(ts))]


def _pd(p, s0, s1):
    dx, dy = s1[0] - s0[0], s1[1] - s0[1]
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((p[0] - s0[0]) * dx + (p[1] - s0[1]) * dy) / L2))
    return math.hypot(p[0] - s0[0] - u * dx, p[1] - s0[1] - u * dy)


def gap(t):
    a = (t.GetStart().x / MM, t.GetStart().y / MM)
    z = (t.GetEnd().x / MM, t.GetEnd().y / MM)
    w = t.GetWidth() / 2 / MM
    best = 9.0
    for q in items:
        if q.GetNetname() == t.GetNetname():
            continue
        if q.GetClass() == 'PCB_VIA':
            c = (q.GetPosition().x / MM, q.GetPosition().y / MM)
            d = min(_pd(c, a, z), 9) - w - q.Cast().GetWidth(pcbnew.F_Cu) / 2 / MM
        elif q.GetLayer() == t.GetLayer():
            q0 = (q.GetStart().x / MM, q.GetStart().y / MM)
            q1 = (q.GetEnd().x / MM, q.GetEnd().y / MM)
            d = min(_pd(a, q0, q1), _pd(z, q0, q1), _pd(q0, a, z), _pd(q1, a, z)) - w - q.GetWidth() / 2 / MM
        else:
            continue
        best = min(best, d)
    return best


tight = 0
for t in items:
    u = t.m_Uuid.AsString()
    if u in widened and gap(t) < (0.15 if 'DDR' in cls(t).split(',') else 0.127) - 1e-4:
        t.SetWidth(widened.pop(u))
        tight += 1
b.Save(PCB)
print('narrowed %d segments to 0.127 mm; widened %d open-board segments to 0.127 mm (%d left as they were: '
      'too close to a neighbour for the class clearance)' % (narrowed, len(widened), tight))
SKIP = ('unconnected_items', 'track_dangling', 'via_dangling', 'isolated_copper')
for rnd in range(4):
    rpt = PCB + '.wf.json'
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--refill-zones', '-o', rpt, PCB],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = json.load(open(rpt))
    os.remove(rpt)
    bad = set()
    for v in d.get('violations', []):
        if v['type'].startswith(('silk', 'text')) or v['type'] in SKIP:
            continue
        for it in v.get('items', []):
            if it.get('uuid') in widened:
                bad.add(it.get('uuid'))
    if not bad:
        break
    b = pcbnew.LoadBoard(PCB)
    ts = b.Tracks()
    for i in range(len(ts)):
        u = ts[i].m_Uuid.AsString()
        if u in bad:
            ts[i].SetWidth(widened.pop(u))
    b.Save(PCB)
    print('round %d: %d widened segments clashed, put back to their old width' % (rnd + 1, len(bad)))
print('kept widened: %d segments' % len(widened))
