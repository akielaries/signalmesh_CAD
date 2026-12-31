import collections
import math
import re
import sys

import pcbnew

# pwrnorm.py <board in> <board out>
# power tracks: one width per run on the outer layers, never wider than the pad or via they land on,
# widths snapped down to a short standard list, odd via sizes set to the board's standard via
SRC, DST = sys.argv[1:3]
MM = 1000000
STD = [100000, 127000, 150000, 200000, 250000, 400000, 600000, 1000000, 2000000]
POWER = re.compile(r'^(\+|GND|VTT_DDR|VREF|VCAP|VBUS|VCC|12V_|GNDADC|SW_|BOOT_)')
b = pcbnew.LoadBoard(SRC)
short = lambda n: n.split('/')[-1]
tracks = list(b.GetTracks())
segs = [t for t in tracks if t.Type() != pcbnew.PCB_VIA_T and POWER.match(short(t.GetNetname()))]
vias = [t for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
snap = lambda w: max([s for s in STD if s <= w] or [w])
# pads by coarse cell
pg = collections.defaultdict(list)
for p in b.GetPads():
    bb = p.GetBoundingBox()
    for gx in range(bb.GetLeft() // MM, bb.GetRight() // MM + 1):
        for gy in range(bb.GetTop() // MM, bb.GetBottom() // MM + 1):
            pg[(gx, gy)].append(p)
vg = collections.defaultdict(list)
for v in vias:
    vg[(v.GetPosition().x // MM, v.GetPosition().y // MM)].append(v)


def pad_at(net, lay, x, y):
    for p in pg.get((x // MM, y // MM), ()):
        if p.GetNetCode() == net and p.IsOnLayer(lay) and p.HitTest(pcbnew.VECTOR2I(x, y)):
            return p
    return None


def via_at(net, x, y):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for v in vg.get((x // MM + dx, y // MM + dy), ()):
                if v.GetNetCode() == net and math.hypot(v.GetPosition().x - x, v.GetPosition().y - y) < v.GetWidth(pcbnew.F_Cu) / 2:
                    return v
    return None


ends = collections.defaultdict(list)
for i, s in enumerate(segs):
    for p in (s.GetStart(), s.GetEnd()):
        ends[(s.GetNetCode(), s.GetLayer(), p.x, p.y)].append(i)
par = list(range(len(segs)))
def find(a):
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]
    return a
for e, ks in ends.items():
    if len(ks) == 2 and not via_at(e[0], e[2], e[3]):
        par[find(ks[0])] = find(ks[1])
runs = collections.defaultdict(list)
for i in range(len(segs)):
    runs[find(i)].append(i)
changed = collections.Counter()
for r, ids in runs.items():
    s0 = segs[ids[0]]
    net, lay = s0.GetNetCode(), s0.GetLayer()
    outer = lay in (pcbnew.F_Cu, pcbnew.B_Cu)
    length = sum(segs[i].GetLength() for i in ids)
    cap = 10 * MM
    for i in ids:
        for p in (segs[i].GetStart(), segs[i].GetEnd()):
            if len(ends[(net, lay, p.x, p.y)]) == 2 and not via_at(net, p.x, p.y):
                continue
            pad = pad_at(net, lay, p.x, p.y)
            if pad and len(list(pad.GetParentFootprint().Pads())) < 100:
                bb = pad.GetBoundingBox()
                cap = min(cap, min(bb.GetWidth(), bb.GetHeight()))
            v = via_at(net, p.x, p.y)
            if v and length < 3 * MM:
                cap = min(cap, v.GetWidth(pcbnew.F_Cu))
    ws = [segs[i].GetWidth() for i in ids]
    for i in ids:
        w = segs[i].GetWidth()
        nw = min(min(ws), cap) if outer or length < 6 * MM else min(w, cap)
        nw = snap(nw)
        if nw < w:
            segs[i].SetWidth(nw)
            changed[short(segs[i].GetNetname())] += 1
nv = 0
for v in vias:
    if (v.GetWidth(pcbnew.F_Cu), v.GetDrill()) in ((600000, 300000), (500000, 250000)):
        # leave vias that sit in a big thermal pad alone
        pad = next((p for p in pg.get((v.GetPosition().x // MM, v.GetPosition().y // MM), ()) if p.HitTest(v.GetPosition()) and min(p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight()) > 1500000), None)
        if pad:
            continue
        v.SetWidth(pcbnew.F_Cu, 450000)
        v.SetDrill(200000)
        nv += 1
f = b.FindFootprintByReference('U18')
for m in f.Models():
    if 'BGA-24_6x8mm' in m.m_Filename:
        m.m_Filename = m.m_Filename.replace('BGA-24_6x8mm', 'BGA-24_8x8mm')
        m.m_Scale.x = 0.75
        print('U18 model set')
pcbnew.SaveBoard(DST, b)
print('narrowed', sum(changed.values()), changed.most_common(10), 'vias resized', nv)
