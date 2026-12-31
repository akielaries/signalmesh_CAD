#!/bin/bash
# winstep.sh <tag> <cur base> x0 y0 x1 y1 <target nets, space separated in one arg>: region re-route with a high
# via price on three seeds; keep the result with the fewest board vias if nothing opens and no rule breaks
S=/tmp/claude-1000/s/808217834692/scratchpad; cd $S/zs_1229; PY=$HOME/.venvs/mcb/bin/python; tag=$1; cur=$2; x0=$3; y0=$4; x1=$5; y1=$6; T=$7
s0=$($PY vstat.py $cur.kicad_pcb $T 2>/dev/null | grep STAT); best=""; bv=$(echo $s0 | awk '{print $2}'); t0=$(echo $s0 | awk '{print $4}'); l0=$(echo $s0 | awk '{print $3}')
pids=""
for sd in ${SEEDS:-1 2 3 4 5 6}; do
  h=$(python3 -c "print([0.5,1.0,2.0,4.0][$sd%4])"); v=$(python3 -c "print([30,45,20,60,25,40][$sd%6])")
  PF_POURW=4 PF_SEED=$sd PF_ITERS=200 PF_TRIALS=100 PF_REPAIR=250 PF_MAXB=6 PF_HINC=$h PF_VIA=$v PF_HARD='SYSCLK|SWCLK|SWDIO|BP_SYNC_CLK|MDI' timeout ${TMO:-600} $PY pf.py $cur.kicad_pcb $cur.json pf_${tag}$sd.json $x0 $y0 $x1 $y1 > pf_${tag}$sd.log 2>&1 &
  pids="$pids $!"
done
wait $pids
for sd in ${SEEDS:-1 2 3 4 5 6}; do
  res=$(grep "^result" pf_${tag}$sd.log | tail -1)
  case "$res" in *"lost []"*) ;; *) echo "  $tag$sd: no clean result (${res:0:120})"; continue;; esac
  ./pfapply.sh pf_${tag}$sd $cur w_${tag}$sd > w_${tag}$sd.log 2>&1
  u=$(python3 -c "import json;print(len(json.load(open('w_${tag}$sd/try.json'))['unconnected_items']))" 2>/dev/null)
  nv=$(python3 $S/k1_0102/cmp.py $cur.json w_${tag}$sd/try.json 0 2>/dev/null | tail -1 | sed 's/.*new real violations \([0-9]*\).*/\1/')
  s1=$($PY vstat.py w_${tag}$sd/MAIN_COMPUTE_BOARD.kicad_pcb $T 2>/dev/null | grep STAT); v1=$(echo $s1 | awk '{print $2}'); t1=$(echo $s1 | awk '{print $4}'); l1=$(echo $s1 | awk '{print $3}')
  echo "  $tag$sd: open=$u newviol=$nv board vias $(echo $s0 | awk '{print $2}') -> $v1, target vias $t0 -> $t1, length $l0 -> $l1"
  if [ "$u" = 0 ] && [ "$nv" = 0 ] && [ -n "$v1" ] && [ "$v1" -lt "$bv" ] && [ "$t1" -le "$t0" ] && [ "$l1" -le $((l0 + 40)) ]; then bv=$v1; best=$sd; fi
done
if [ -n "$best" ]; then cp w_${tag}$best/MAIN_COMPUTE_BOARD.kicad_pcb ws_$tag.kicad_pcb; cp w_${tag}$best/try.json ws_$tag.json; echo "$tag KEPT seed $best -> ws_$tag"; else echo "$tag no gain"; fi
