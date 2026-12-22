import json
import os
import uuid

# AUDIO_CTRL.kicad_pro from the OSC_CTRL project settings: JLCPCB 2 layer economic rules, 0.25 mm signals,
# 0.4 mm supply and ground. clearance and hole checks are errors here (OSC_CTRL ignores them). usage: pro.py
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', '..', '..', 'OSC_CTRL', 'v1_r1', 'OSC_CTRL.kicad_pro')
OUT = os.path.join(HERE, '..', 'AUDIO_CTRL.kicad_pro')
POWER = ['+5V', '-5V', 'GND', 'FX_GND', '*_+5V', '*_-5V', '*_5V_IN']

d = json.load(open(SRC))
d['meta']['filename'] = 'AUDIO_CTRL.kicad_pro'
ds = d['board']['design_settings']
ds['rules'].update({'min_resolved_spokes': 1, 'min_clearance': 0.15, 'min_track_width': 0.15,
                    'min_copper_edge_clearance': 0.3,
                    'min_hole_clearance': 0.25, 'min_hole_to_hole': 0.25, 'min_through_hole_diameter': 0.3,
                    'min_via_diameter': 0.5, 'min_via_annular_width': 0.1, 'min_text_height': 0.4,
                    'min_text_thickness': 0.05, 'min_silk_clearance': 0.0})
ds['track_widths'] = [0.0, 0.25, 0.4]
ds['via_dimensions'] = [{'diameter': 0.0, 'drill': 0.0}, {'diameter': 0.6, 'drill': 0.3}]
sev = ds['rule_severities']
for k in ('clearance', 'hole_clearance', 'annular_width', 'drill_out_of_range'):
    sev[k] = 'error'
for k in ('lib_footprint_issues', 'lib_footprint_mismatch'):
    sev[k] = 'ignore'
base = dict(d['net_settings']['classes'][0])
base.update({'name': 'Default', 'clearance': 0.2, 'track_width': 0.25, 'via_diameter': 0.6, 'via_drill': 0.3,
             'priority': 2147483647})
pwr = dict(base)
pwr.update({'name': 'PWR', 'track_width': 0.4, 'priority': 0})
for k in ('bus_width', 'wire_width', 'line_style'):
    pwr.pop(k, None)
d['net_settings']['classes'] = [base, pwr]
d['net_settings']['netclass_patterns'] = [{'netclass': 'PWR', 'pattern': p} for p in POWER]
d['sheets'] = [[str(uuid.uuid4()), 'Root']]
d['boards'] = []
d['text_variables'] = {}
json.dump(d, open(OUT, 'w'), indent=2)
open(OUT, 'a').write('\n')
print('wrote', os.path.abspath(OUT))
