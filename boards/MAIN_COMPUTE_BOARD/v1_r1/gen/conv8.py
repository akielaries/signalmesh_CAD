import sys

import pcbnew

# 10 -> 8 copper layers: drop In7 (signal) and In8 (gnd plane), giving F / GND / In2 / GND / PWR / In5 / GND / B.
# tracks on In7 are removed (their nets are re-routed later), zones on In7 / In8 lose those layers (or go,
# if nothing else is left), then the board is set to 8 copper layers. usage: conv8.py <board>
PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
L7 = b.GetLayerID('In7.Cu')
L8 = b.GetLayerID('In8.Cu')
GRAVE = []
ts = b.Tracks()
kill = [ts[i] for i in range(len(ts)) if ts[i].GetClass() != 'PCB_VIA' and ts[i].GetLayer() == L7]
nets = sorted({t.GetNetname() for t in kill})
mm = sum(t.GetLength() for t in kill) / 1e6
for t in kill:
    b.Remove(t)
GRAVE.extend(kill)
zs = b.Zones()
zkill, ztrim = [], 0
for i in range(len(zs)):
    z = zs[i]
    ls = z.GetLayerSet()
    if not (ls.Contains(L7) or ls.Contains(L8)):
        continue
    ls.RemoveLayer(L7)
    ls.RemoveLayer(L8)
    if ls.CuStack().size() == 0 and not z.GetIsRuleArea():
        zkill.append(z)
    elif z.GetIsRuleArea() and ls.Seq().size() == 0:
        zkill.append(z)
    else:
        z.SetLayerSet(ls)
        ztrim += 1
for z in zkill:
    b.Remove(z)
GRAVE.extend(zkill)
b.SetCopperLayerCount(8)
b.Save(PCB)
open(PCB + '.in7nets', 'w').write('\n'.join(nets))
print('removed %d In7 segments (%.0f mm, %d nets); zones removed %d, trimmed %d; copper layers now %d' %
      (len(kill), mm, len(nets), len(zkill), ztrim, b.GetCopperLayerCount()))
