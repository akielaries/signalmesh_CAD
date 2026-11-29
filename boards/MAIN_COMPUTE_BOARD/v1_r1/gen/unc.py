import sys

import pcbnew

# uncapped unconnected count (kicad-cli drc stops listing at 499): refill zones, rebuild connectivity and
# ask kicad for its own unconnected-item count. prints one number. usage: unc.py <board>
b = pcbnew.LoadBoard(sys.argv[1])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
print(b.GetConnectivity().GetUnconnectedCount(False))
