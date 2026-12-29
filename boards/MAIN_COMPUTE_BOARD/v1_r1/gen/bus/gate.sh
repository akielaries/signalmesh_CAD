#!/bin/bash
# b1/gate.sh <list of nets, one per open connection> : route one connection at a time, keep only if drc stays clean
S=/tmp/claude-1000/s/808217834692/scratchpad; G=/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD/v1_r1/gen; PY=$HOME/.venvs/mcb/bin/python
cd $S/b1; W=MAIN_COMPUTE_BOARD.kicad_pcb
while read net; do
  [ -z "$net" ] && continue
  ok=0
  for lay in F.Cu,In2.Cu,In5.Cu,B.Cu F.Cu,In2.Cu,In5.Cu,B.Cu,In4.Cu; do
    rm -f mz_items.json
    r=$(MZIN4=6 $PY ../mz3.py $W "$net" $S/b1/mz_items.json $lay 10 6000000 2>/dev/null | tail -1 | cut -c1-70)
    [ -s mz_items.json ] || { echo "$net nopath ${lay: -6} $r"; continue; }
    cp $W mz_keep.kicad_pcb; $PY $G/addonly.py dump $W mz_b.json >/dev/null 2>&1
    python3 -c "import json;json.dump(json.load(open('mz_b.json'))+json.load(open('mz_items.json')),open('mz_a.json','w'))"
    $PY $G/addonly.py add mz_keep.kicad_pcb mz_b.json mz_a.json $W >/dev/null 2>&1
    cp $S/pro.orig MAIN_COMPUTE_BOARD.kicad_pro
    kicad-cli pcb drc --refill-zones --all-track-errors --format json -o drc_mz.json $W >/dev/null 2>&1
    res=$(python3 cmp.py drc_ref.json drc_mz.json 0 | head -1)
    u0=$(python3 -c "import json;print(len(json.load(open('drc_ref.json'))['unconnected_items']))"); u1=$(echo "$res" | cut -d' ' -f2); nb=$(echo "$res" | cut -d' ' -f6)
    if [ "$nb" = "0" ] && [ "$u1" -lt "$u0" ]; then echo "$net kept $u0 -> $u1 ${lay: -6}"; cp drc_mz.json drc_ref.json; ok=1; break
    else echo "$net rejected $u0 -> $u1 new=$nb"; cp mz_keep.kicad_pcb $W; fi
  done
done < $1
cp $W s5_routed.kicad_pcb; echo "done open $(python3 -c "import json;print(len(json.load(open('drc_ref.json'))['unconnected_items']))")"
