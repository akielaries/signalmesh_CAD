import sys

import pcbnew

# temporary track/via keep-out over the stm32 <-> fpga corridor so automated routing of other nets goes round
# it (the corridor is left for the hand-routed bus). usage: keepcorr.py <board> add|remove
PCB, MODE = sys.argv[1], sys.argv[2]
import os
NAME = os.environ.get('KO_NAME', 'CORRIDOR_TMP')
X0, Y0, X1, Y1 = (float(v) for v in os.environ.get('KO_BOX', '134.6,82.0,149.6,108.0').split(','))
b = pcbnew.LoadBoard(PCB)
zs = b.Zones()
old = [zs[i] for i in range(len(zs)) if zs[i].GetZoneName() == NAME]
for z in old:
    b.Remove(z)
if MODE == 'add':
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetZoneName(NAME)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(False)
    ls = pcbnew.LSET()
    for ly in os.environ.get('KO_LAYERS', 'F.Cu,In2.Cu,In5.Cu,B.Cu').split(','):
        ls.AddLayer(b.GetLayerID(ly))
    z.SetLayerSet(ls)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
        o.Append(int(x * 1e6), int(y * 1e6))
    b.Add(z)
b.Save(PCB)
print('corridor keep-out %s (removed %d old)' % ('added' if MODE == 'add' else 'removed', len(old)))
