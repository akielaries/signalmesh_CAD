#!/usr/bin/env bash
# ci only: regenerates the heat / supply / crosstalk maps and 3d viewers inside the kicad/kicad:10.0-full
# container (it has kicad's python with pcbnew) and stages them under maps_staged/ with their repo paths, so
# the deploy job can lay them over the committed copies before the site is built
#
# usage (from the repo root, inside the container): tools/ci_maps.sh
set -euo pipefail
git config --global --add safe.directory '*'

apt-get update
apt-get install -y --no-install-recommends python3-numpy python3-scipy python3-matplotlib python3-pil

# boards saved by a newer pcbnew are converted to the 10.0 format on this checkout only
for cfg in sim/physics/thermal/*.json; do
  board=$(python3 -c "import json,os,sys; c=json.load(open(sys.argv[1])); print(os.path.normpath(os.path.join(os.path.dirname(sys.argv[1]), c['board'])))" "$cfg")
  python3 tools/downconv.py "$board"
done

MAPS_PYTHON=python3 bash tools/maps.sh

mkdir -p maps_staged
find boards -path '*/docs/export/*' \( -name '*_viewer.html' -o -name '*_thermal.json' -o -name '*_temperature.png' \
  -o -name '*_temperature_layers.png' -o -name '*_voltage_drop.png' -o -name '*_current_density.png' -o -name '*_crosstalk.png' \) \
  -exec cp --parents {} maps_staged/ \;
find maps_staged -type f | sort
