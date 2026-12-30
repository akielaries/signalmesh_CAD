# board maps: heat, supply current, crosstalk

`board_maps.py` reads a KiCad board and draws how it behaves when powered:

- temperature rise of every copper layer (steady state, still air)
- supply voltage drop and current density in the power copper, and the heat that copper makes
- crosstalk coupling of every signal track to its nearest other signal
- one self-contained 3D layer viewer (`<board>_viewer.html`) with those maps lit up on the copper

Run it with KiCad's Python (needs pcbnew, numpy, scipy, pillow, matplotlib):

    ~/.venvs/mcb/bin/python sim/physics/thermal/board_maps.py sim/physics/thermal/backplane.json

Everything a board needs is in its json file: stack-up, cooling, watts per part, the supply path (source, loads,
fuse and shunts) and which nets to leave out of the crosstalk map. Results for the backplane and a plain-language
explanation of the terms: `boards/BACKPLANE/v1_r1/docs/maps.md`.

It is a layered model (one node per copper layer and 0.5 mm cell), good to about +/-25 percent on temperature
rise. For a full 3D solve of the same board there is KiTherm (https://github.com/samerps/KiTherm), which runs
from the command line (`python3 -m kitherm run <board>`) but takes much longer on a board with this much copper.
