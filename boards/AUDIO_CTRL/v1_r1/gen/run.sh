#!/usr/bin/env bash
# rebuild AUDIO_CTRL from scratch: libraries, project file, schematic, placement, routing (KiCad Routing
# Tools plugin), cleanup, title block, then erc / drc reports and a front render in gen/out
# usage: gen/run.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=~/.venvs/mcb/bin/python
KRT=~/.local/share/kicad/10.0/3rdparty/plugins/com_github_drandyhaas_kicadroutingtools/py_router/route.py
TB=../../MAIN_COMPUTE_BOARD/v1_r1/gen/titleblock.py
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT

$PY gen/lib.py
python3 gen/pro.py
$PY gen/build.py
$PY gen/pcb.py gen/out/out.net AUDIO_CTRL.kicad_pcb
cp AUDIO_CTRL.kicad_pcb gen/out/AUDIO_CTRL_placed.kicad_pcb

# route in a scratch copy, so the router never touches the project file
cp AUDIO_CTRL.kicad_pcb AUDIO_CTRL.kicad_pro "$W"/
(cd "$W" && KICAD_IMPROVEMENT_GATE=0 $PY "$KRT" AUDIO_CTRL.kicad_pcb --output routed.kicad_pcb \
    --layers F.Cu B.Cu --track-width 0.25 --clearance 0.2 --via-size 0.6 --via-drill 0.3 \
    --power-nets '*5V*' '-5V' 'GND' 'FX_GND' '*_IN' --power-nets-widths 0.4 0.4 0.4 0.4 0.4 \
    --escalation off --strict-sizes --no-fix-drc-settings --keep-input-copper > route.log 2>&1) || true
cp "$W/route.log" gen/out/route.log
grep '^JSON_SUMMARY_MIN' gen/out/route.log | cut -c1-200
cp "$W/routed.kicad_pcb" AUDIO_CTRL.kicad_pcb
$PY gen/finish.py AUDIO_CTRL.kicad_pcb 2>&1 | grep -v -e 'assert' -e 'swig'
cp AUDIO_CTRL.kicad_pro "$W/pro.keep"
python3 "$TB" AUDIO_CTRL.kicad_pcb gen/title_art.txt 'Audio Ctrl Board' 'v1 rev1 12/21/2026' 150.0 60.0

kicad-cli sch erc --severity-all -o gen/out/erc.rpt AUDIO_CTRL.kicad_sch | tail -1
kicad-cli pcb drc --schematic-parity --refill-zones --save-board --severity-all -o gen/out/drc.rpt \
    AUDIO_CTRL.kicad_pcb | tail -1
cp "$W/pro.keep" AUDIO_CTRL.kicad_pro
grep -E '^\*\* Found' gen/out/drc.rpt
grep -E '^\[' gen/out/drc.rpt | sed 's/(.*//' | sort | uniq -c
for side in top bottom; do
    kicad-cli pcb render --side $side --width 2400 --height 1400 --quality high --zoom 1.1 \
        -o gen/out/AUDIO_CTRL_3d_$side.png AUDIO_CTRL.kicad_pcb | tail -1
done
cp AUDIO_CTRL.kicad_pro "$W/pro.keep2"; cmp -s "$W/pro.keep" "$W/pro.keep2" || cp "$W/pro.keep" AUDIO_CTRL.kicad_pro
