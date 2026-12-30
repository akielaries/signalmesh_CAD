#!/usr/bin/env bash
# regenerate the heat / supply / crosstalk maps and the 3d viewer for every board that has a
# sim/physics/thermal/<name>.json, or only for the names given
#
# usage: tools/maps.sh [name ...]        e.g. tools/maps.sh backplane
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
py="${MAPS_PYTHON:-$HOME/.venvs/mcb/bin/python}"
cd "$repo/sim/physics/thermal"
if [ "$#" -gt 0 ]; then
  set -- "${@/%/.json}"
else
  set -- *.json
fi
for cfg in "$@"; do
  "$py" board_maps.py "$cfg" 2>&1 | grep -v -e 'Debug' -e 'memory leak' -e '^$' || true
done
