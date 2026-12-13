import json
import sys

import pcbnew

# prepare a down-converted copy for the kicad routing tools plugin router: front-only sfp cage keep-outs, and a
# no-tracks rule area over every non-ground pour on a signal layer so new tracks cannot split it (vias stay
# allowed). all are named KRT_KO_TMP / SFP_KO_TMP and removed again with keepcorr.py
# usage: krtprep.py <board> <sfp_ko.json>
b = pcbnew.LoadBoard(sys.argv[1])
SIG = {'F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu'}


def area(name, layer, pts):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(False)
    z.SetZoneName(name)
    z.SetLayer(layer)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(int(x), int(y))
    b.Add(z)


for pts in json.load(open(sys.argv[2])):
    area('SFP_KO_TMP', pcbnew.F_Cu, [(x * 1e6, y * 1e6) for x, y in pts])
n = 0
zs = [b.Zones()[i] for i in range(len(b.Zones()))]
for z in zs:
    if z.GetIsRuleArea() or z.GetNetname() in ('GND', ''):
        continue
    # the back-side +12V pour is a fill of convenience: tracks may cut through it (it re-pours around them)
    if z.GetNetname() == '+12V' and b.GetLayerName(z.GetLayerSet().CuStack()[0]) == 'B.Cu':
        continue
    for ly in z.GetLayerSet().CuStack():
        if b.GetLayerName(ly) in SIG:
            o = z.Outline()
            for k in range(o.OutlineCount()):
                c = o.Outline(k)
                area('KRT_KO_TMP', ly, [(c.CPoint(j).x, c.CPoint(j).y) for j in range(c.PointCount())])
                n += 1
b.Save(sys.argv[1])
print('pour keep-outs added: %d' % n)
