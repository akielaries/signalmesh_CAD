import collections
import sys

import pcbnew

# silkscreen blocks on the fx card: every ic gets a labelled outline around itself and the passives that
# belong to it (the ones sharing the most signal nets with it). also gives the reverb module its 3d body.
# usage: blocks.py <board>
PCB = sys.argv[1]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
NAME = {'U4': 'VCA L', 'U8': 'VCA R', 'U30': 'FILTER OUT L', 'U34': 'FILTER OUT R', 'U31': 'SVF L', 'U35': 'SVF R',
        'U32': 'RESONANCE L', 'U36': 'RESONANCE R', 'U33': 'MODE L', 'U37': 'MODE R', 'U400': 'REV SEND',
        'U403': 'REV VCA', 'U70': 'BBD L', 'U71': 'BBD R', 'U302': 'DLY VCA L', 'U304': 'DLY VCA R',
        'U301': 'DELAY L', 'U303': 'DELAY R', 'U306': 'DLY MIX', 'U405': 'REV BYPASS', 'U73': 'BBD IN',
        'U5': 'CUTOFF CV', 'U305': 'DLY TIME', 'U402': 'REV BUF', 'U6': 'FILTER BYPASS', 'U11': '+5V REG',
        'U401': 'REVERB', 'U72': 'BBD CLOCK', 'U300': 'DLY CV', 'U12': '-5V PUMP', 'U74': 'CHORUS OUT',
        'U404': 'REV SUM', 'U77': 'VMID', 'U75': 'CHORUS MIX', 'U307': 'DLY BYPASS', 'U76': 'CHORUS BYPASS'}
RAIL = lambda n: n == '' or 'GND' in n or '5V' in n or '12V' in n or n.startswith('unconnected')
b = pcbnew.LoadBoard(PCB)
fp = {f.GetReference(): f for f in b.GetFootprints()}
nets = {r: {p.GetNetname() for p in f.Pads()} for r, f in fp.items()}
ics = [r for r in NAME if r in fp]
members = collections.defaultdict(list)
for r, f in fp.items():
    if r in ics or r[0] not in 'RCQDL' and not r.startswith('FB'):
        continue
    if f.GetPosition().y / MM < 111:
        continue
    sig = {n for n in nets[r] if not RAIL(n)}
    best = max(ics, key=lambda u: (len(sig & nets[u]), -abs(fp[u].GetPosition().x - f.GetPosition().x) - abs(fp[u].GetPosition().y - f.GetPosition().y)))
    if sig & nets[best] or all(RAIL(n) for n in nets[r]):
        d = abs(fp[best].GetPosition().x - f.GetPosition().x) + abs(fp[best].GetPosition().y - f.GetPosition().y)
        if d < 12 * MM:
            members[best].append(r)


def crt(f):
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    r = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    return r.GetLeft() / MM, r.GetTop() / MM, r.GetRight() / MM, r.GetBottom() / MM


def box(u, mem):
    q = [crt(fp[u])] + [crt(fp[r]) for r in mem]
    return (min(v[0] for v in q) - 0.3, min(v[1] for v in q) - 0.3, max(v[2] for v in q) + 0.3, max(v[3] for v in q) + 0.3)


hit = lambda a, z: not (a[2] <= z[0] or z[2] <= a[0] or a[3] <= z[1] or z[3] <= a[1])
dist = lambda u, r: abs(fp[u].GetPosition().x - fp[r].GetPosition().x) + abs(fp[u].GetPosition().y - fp[r].GetPosition().y)
# blocks must not overlap: drop the farthest member of an overlapping pair until they are clear
for _ in range(200):
    bx = {u: box(u, members[u]) for u in ics}
    pair = next(((u, v) for i, u in enumerate(ics) for v in ics[i + 1:] if hit(bx[u], bx[v])), None)
    if not pair:
        break
    cand = [(dist(u, r), u, r) for u in pair for r in members[u]]
    if not cand:
        break
    _, u, r = max(cand)
    members[u].remove(r)
n = 0
for u in ics:
    x0, y0, x1, y1 = box(u, members[u])
    r = pcbnew.PCB_SHAPE(b)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(V(x0, y0))
    r.SetEnd(V(x1, y1))
    r.SetLayer(pcbnew.F_SilkS)
    r.SetWidth(int(0.12 * MM))
    b.Add(r)
    t = pcbnew.PCB_TEXT(b)
    t.SetText(NAME[u])
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(int(0.8 * MM), int(0.8 * MM)))
    t.SetTextThickness(int(0.12 * MM))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetPosition(V(x0 + 0.2, y0 - 0.7))
    b.Add(t)
    n += 1
m = fp.get('U401')
if m is not None:
    m3 = pcbnew.FP_3DMODEL()
    m3.m_Filename = '${KIPRJMOD}/3dmodels/Reverb_BTDR-2H.step'
    m.Models().clear()
    m.Models().push_back(m3)
b.Save(PCB)
print('%d labelled blocks' % n)
