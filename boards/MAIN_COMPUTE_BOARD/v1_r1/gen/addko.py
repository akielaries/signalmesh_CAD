import json
import sys

import pcbnew

# temporary board-level copy of the sfp cage keep-outs (the footprint's own rule areas are misplaced after
# down-conversion). front copper only, like the footprint's. usage: addko.py <board> <sfp_ko.json>
b = pcbnew.LoadBoard(sys.argv[1])
for pts in json.load(open(sys.argv[2])):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(False)
    z.SetZoneName('SFP_KO_TMP')
    z.SetLayer(pcbnew.F_Cu)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(int(x * 1e6), int(y * 1e6))
    b.Add(z)
b.Save(sys.argv[1])
print('front-only keep-outs added')
