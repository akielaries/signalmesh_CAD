#!/bin/bash
# rebuild the section from the installed board: rip, place, add planned copper -> sec/w
S=/tmp/claude-1000/s/808217834692/scratchpad; cd $S/sec; P=$HOME/.venvs/mcb/bin/python; G=/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD/v1_r1/gen
$P rip.py ${1:-$S/sw_final4.kicad_pcb} s1.kicad_pcb 2>&1 | grep lifted
$P place.py s1.kicad_pcb s2.kicad_pcb >/dev/null 2>&1
python3 cu.py ids.json cu.json
$P $G/addonly.py dump s2.kicad_pcb b.json 2>/dev/null
python3 -c "import json;json.dump(json.load(open('b.json'))+json.load(open('cu.json')),open('a.json','w'))"
$P $G/addonly.py add s2.kicad_pcb b.json a.json s3.kicad_pcb 2>&1 | tail -1 | cut -c1-60
cp s3.kicad_pcb w/MAIN_COMPUTE_BOARD.kicad_pcb
