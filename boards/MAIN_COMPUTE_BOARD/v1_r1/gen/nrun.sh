#!/bin/bash
# nrun.sh <tag> <board> <hard regex> x0 y0 x1 y1 seeds...: start one pf.py per seed in the background
cd /tmp/claude-1000/s/808217834692/scratchpad/zs_1229; tag=$1; b=$2; hard=$3; x0=$4; y0=$5; x1=$6; y1=$7; shift 7
for sd in "$@"; do
  h=$(python3 -c "print([0.5,1.0,2.0,4.0][$sd%4])"); v=$(python3 -c "print([25,15,40][$sd%3])")
  PF_POURW=4 PF_SEED=$sd PF_ITERS=${ITERS:-260} PF_TRIALS=${TRIALS:-150} PF_REPAIR=${REPAIR:-400} PF_MAXB=6 PF_HINC=$h PF_VIA=$v PF_HARD="$hard" nohup $HOME/.venvs/mcb/bin/python pf.py $b.kicad_pcb $b.json pf_${tag}$sd.json $x0 $y0 $x1 $y1 $EXTRA > pf_${tag}$sd.log 2>&1 &
done
