#!/bin/bash
# rebuild the scratch board up to the lanes: fpga plan, ball nets, lift bp nets, lanes, drc
S=/tmp/claude-1000/s/808217834692/scratchpad; G=/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD/v1_r1/gen; P=$HOME/.venvs/mcb/bin/python; cd $S
$P fpgaB.py b1/s2_west.kicad_pcb b1/report.json b1/westA.json b1/fpgaB.json 2>&1 | grep -v "swig\|Debug" | tail -4 | cut -c1-500
$P applyB.py b1/s2_west.kicad_pcb b1/fpgaB.json b1/t.kicad_pcb 2>&1 | grep -v "swig\|Debug"
python3 -c "import json;d=json.load(open('b1/fpgaB.json'));json.dump(d['items'],open('b1/fpgaB_items.json','w'))"
$P $G/addonly.py dump b1/t.kicad_pcb b1/t.json >/dev/null 2>&1; $P $G/addonly.py add b1/t.kicad_pcb b1/t.json b1/fpgaB_items.json b1/s3_fpga.kicad_pcb >/dev/null 2>&1
cp b1/s3_fpga.kicad_pcb b1/s3b.kicad_pcb; $P rmnets.py b1/s3b.kicad_pcb b1/bpn.json 0 0 400 400 2>&1 | grep removed
$P lanes.py b1/s3b.kicad_pcb b1/report.json b1/westA.json b1/fpgaB.json b1/lanes.json 2>&1 | grep -v "swig\|Debug"
$P $G/addonly.py dump b1/s3b.kicad_pcb b1/t.json >/dev/null 2>&1; $P $G/addonly.py add b1/s3b.kicad_pcb b1/t.json b1/lanes.json b1/s4_lanes.kicad_pcb >/dev/null 2>&1
cp b1/s4_lanes.kicad_pcb b1/MAIN_COMPUTE_BOARD.kicad_pcb; cp pro.orig b1/MAIN_COMPUTE_BOARD.kicad_pro
cd b1; kicad-cli pcb drc --refill-zones --all-track-errors --format json -o drc_s4.json MAIN_COMPUTE_BOARD.kicad_pcb >/dev/null 2>&1
python3 $S/b1/cmp.py $S/drc_inst11.json drc_s4.json
