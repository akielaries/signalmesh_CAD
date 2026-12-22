import collections
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
import sch  # noqa: E402
from sx import netlist  # noqa: E402

# audio control panel schematic: passive pots and switches for the audio cards' control cables
# J1 -> MASTER J119 (drive / tremolo), J2 -> FX J125 (filter), J3 -> FX J126 (chorus / delay / reverb)
# pin n of each panel connector is pin n on the card. usage: build.py <out dir>
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..')
PROJECT = 'AUDIO_CTRL'
sch.LIBS['AUDIO_CTRL'] = os.path.join(HERE, '..', 'AUDIO_CTRL.kicad_sym')

SLIDE = 'AUDIO_CTRL:Potentiometer_Bourns_PTA4543_Single_Slide'
ROTARY = 'AUDIO_CTRL:Potentiometer_Piher_PC-16_Single_Horizontal'
SWITCH = 'AUDIO_CTRL:SW_SRBM149501'
R0402 = 'Resistor_SMD:R_0402_1005Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
FUSE = 'Fuse:Fuse_0603_1608Metric'
LED0603 = 'LED_SMD:LED_0603_1608Metric'
TP = 'TestPoint:TestPoint_Pad_D1.0mm'
HOLE = 'MountingHole:MountingHole_2.2mm_M2_Pad_Via'
SOD323 = 'Diode_SMD:D_SOD-323'

# card side supply nets on the cables, then the panel rails behind the polyfuses. the master card's ground
# (GND) and the fx card's ground (FX_GND) stay apart: the cards join them only through the backplane
RAILS = ['+5V', '-5V', 'DRV_+5V', 'DRV_-5V', 'FILT_5V_IN', 'FILT_+5V', 'FX_5V_IN', 'FX_+5V', 'FX_GND']
d = sch.Design(PROJECT, RAILS)


def r(s, a, b, val, ref=None):
    return s.add('Device:R_Small', {'1': a, '2': b}, value=val, fp=R0402, ref=ref, prefix='R')


def cap(s, a, b, val='100nF'):
    return s.add('Device:C_Small', {'1': a, '2': b}, value=val, fp=C0402, prefix='C')


def pot(s, ref, sig, lo, hi, kind, label, val='10k'):
    # pin 3 is the top of a slide / clockwise end of a rotary, so up / clockwise raises the voltage
    fp = SLIDE if kind == 'slide' else ROTARY
    return s.add('Device:R_Potentiometer', {'1': lo, '2': sig, '3': hi}, value=val, fp=fp, ref=ref,
                 props={'Panel': label}, by='num')


def onoff(s, ref, sig, lo, hi, label):
    # positions 1-2 off (pin to the card's ground), 3-4 on (pin to the card's +5 V): driven both ways, so
    # the level does not depend on the card's pull resistor
    return s.add('AUDIO_CTRL:SRBM149501', {'1F': sig, '2F': lo, '3F': lo, '4F': hi, '5F': hi}, value='SRBM149501',
                 fp=SWITCH, ref=ref, props={'Panel': label}, by='num')


def supply(s, fuse_ref, raw, rail, gnd, led_ref):
    # polyfuse into the panel rail, 100nF at the connector, test points, power led
    s.add('Device:Polyfuse_Small', {'1': raw, '2': rail}, value='0.2A hold', fp=FUSE, ref=fuse_ref, by='num')
    cap(s, rail, gnd)
    s.add('Connector:TestPoint', {'1': rail}, value=rail, fp=TP, prefix='TP')
    if led_ref:
        r(s, rail, '.' + led_ref + '_A', '4.7k')
        s.add('Device:LED_Small', {'1': gnd, '2': '.' + led_ref + '_A'}, value='GREEN', fp=LED0603, ref=led_ref,
              by='num')


# master card, J119: drive (FXA) and tremolo
m = d.sheet('MASTER', 'AUDIO_CTRL drive / tremolo (MASTER J119)')
m.note('J1 mates MASTER J119 (DRIVE CTRL). pin n = card pin n. card rails +5V / -5V / GND, fused to DRV_+5V / DRV_-5V')
m.note('DRIVE (FXA_CV1): 100k per side into the LM13700 bias pins, which sit about 1.2 V above -5V. bipolar: pot from '
       'DRV_+5V to DRV_-5V through 1.1k, so the slide spans -4.0 .. +5 V and the bottom just turns the vca off')
m.note('TREM RATE / DEPTH: 0 .. 5 V into 1k + 100k to a virtual ground. switches: FXA_D1 (drive in, no pull on the '
       'card) and TREM_EN (100k pull-down on the card) are driven to DRV_+5V or GND')
m.add('AUDIO_CTRL:FFC2B28-10-G', {'1': '+5V', '2': '-5V', '3': 'GND', '4': 'FXA_CV1', '5': 'GND', '6': 'FXA_D1',
                                  '7': 'GND', '8': 'TREM_RATE_FFC', '9': 'TREM_DEPTH_FFC', '10': 'TREM_EN_FFC',
                                  'S1': 'GND', 'S2': 'GND'},
      value='DRIVE CTRL', fp='AUDIO_CTRL:GCT_FFC2B28-10-G', ref='J1', by='num')
supply(m, 'F1', '+5V', 'DRV_+5V', 'GND', 'D1')
supply(m, 'F2', '-5V', 'DRV_-5V', 'GND', None)
m.add('Connector:TestPoint', {'1': 'GND'}, value='GND', fp=TP, prefix='TP')
pot(m, 'RV1', 'FXA_CV1', '.DRV_LO', 'DRV_+5V', 'slide', 'DRIVE')
r(m, '.DRV_LO', 'DRV_-5V', '1.1k')
onoff(m, 'S1', 'FXA_D1', 'GND', 'DRV_+5V', 'DRIVE D1')
pot(m, 'RV2', 'TREM_RATE_FFC', 'GND', 'DRV_+5V', 'rotary', 'RATE')
pot(m, 'RV3', 'TREM_DEPTH_FFC', 'GND', 'DRV_+5V', 'slide', 'DEPTH')
onoff(m, 'S2', 'TREM_EN_FFC', 'GND', 'DRV_+5V', 'TREM ON')

# fx card, J125: filter
f = d.sheet('FILTER', 'AUDIO_CTRL filter (FX J125)')
f.note('J2 mates FX J125 (FILTER CTRL). pin n = card pin n. card rail FX_+5V fused to FILT_+5V, ground FX_GND')
f.note('CUTOFF (MF_CV_CUTOFF): 4 x 100k into LM13700 bias pins at about -3.8 V (25k load). RES, VCA: 2 x 100k the same '
       'way. CUTOFF 2 (VCF_CV_CUTOFF) and MOD (CV_MOD): 100k into a virtual ground. all 0 .. 5 V, no -5 V on this cable')
f.note('MODE: one 4 position switch encodes MODE_B / MODE_A for the 4052: 1 LP (00), 2 BP (01), 3 HP (10), 4 NOTCH (11), '
       'diodes for position 4 and 100k pull-downs here (the card has none). MODE SEL drives VCF_MODE_SEL both ways')
f.add('AUDIO_CTRL:FFC2B28-20-G', dict({'1': 'FILT_5V_IN', '2': 'FX_GND', '3': 'MF_CV_CUTOFF', '4': 'VCF_CV_CUTOFF',
                                       '5': 'MF_CV_RES', '6': 'CV_VCA', '7': 'CV_MOD', '8': 'MODE_A', '9': 'MODE_B',
                                       '10': 'VCF_MODE_SEL', '11': 'FX_GND', 'S1': 'FX_GND', 'S2': 'FX_GND'},
                                      **{str(i): 'NC' for i in range(12, 21)}),
      value='FILTER CTRL', fp='AUDIO_CTRL:GCT_FFC2B28-20-G', ref='J2', by='num')
supply(f, 'F3', 'FILT_5V_IN', 'FILT_+5V', 'FX_GND', 'D2')
f.add('Connector:TestPoint', {'1': 'FX_GND'}, value='FX_GND', fp=TP, prefix='TP')
pot(f, 'RV4', 'MF_CV_CUTOFF', 'FX_GND', 'FILT_+5V', 'rotary', 'CUTOFF')
pot(f, 'RV5', 'VCF_CV_CUTOFF', 'FX_GND', 'FILT_+5V', 'rotary', 'CUTOFF 2')
pot(f, 'RV6', 'MF_CV_RES', 'FX_GND', 'FILT_+5V', 'slide', 'RES')
pot(f, 'RV7', 'CV_VCA', 'FX_GND', 'FILT_+5V', 'slide', 'VCA')
pot(f, 'RV8', 'CV_MOD', 'FX_GND', 'FILT_+5V', 'slide', 'MOD')
f.add('AUDIO_CTRL:SRBM149501', {'1F': 'FILT_+5V', '2F': 'NC', '3F': 'MODE_A', '4F': 'MODE_B', '5F': '.MODE_AB'},
      value='SRBM149501', fp=SWITCH, ref='S3', props={'Panel': 'MODE'}, by='num')
f.add('Diode:1N4148WS', {'1': 'MODE_A', '2': '.MODE_AB'}, value='1N4148WS', fp=SOD323, ref='D4', by='num')
f.add('Diode:1N4148WS', {'1': 'MODE_B', '2': '.MODE_AB'}, value='1N4148WS', fp=SOD323, ref='D5', by='num')
r(f, 'MODE_A', 'FX_GND', '100k')
r(f, 'MODE_B', 'FX_GND', '100k')
onoff(f, 'S4', 'VCF_MODE_SEL', 'FX_GND', 'FILT_+5V', 'MODE SEL')

# fx card, J126: chorus, delay, reverb
x = d.sheet('FX', 'AUDIO_CTRL chorus / delay / reverb (FX J126)')
x.note('J3 mates FX J126 (FX CTRL). pin n = card pin n. card rail FX_+5V fused to FX_+5V here, ground FX_GND')
x.note('CHORUS CV (FXB_CV1): 220k into the MN3101 clock node, 0 .. 5 V. FB, DLY MIX, REV MIX: 0 .. 5 V into 1k + 100k '
       'to a virtual ground. FXB_D1 / FXB_EN3 are the chorus enables (4053 select, 100k pull-downs on the card)')
x.note('DLY TIME: PT2399 time falls from about 480 to 45 ms as the pin goes 4.8 .. 0 V and stalls above 4.8 V. 510R at '
       'the top end caps it at 4.76 V; reverse log (C taper) pot spreads the long end over the travel')
x.add('AUDIO_CTRL:FFC2B28-20-G', dict({'1': 'FX_5V_IN', '2': 'FX_GND', '3': 'FXB_CV1', '4': 'FXB_D1', '5': 'FXB_EN3',
                                       '6': 'FX_GND', '7': 'DLY_TIME_FFC', '8': 'DLY_FB_FFC', '9': 'DLY_MIX_FFC',
                                       '10': 'NC', '11': 'REV_MIX_FFC', '12': 'REV_EN_FFC', '13': 'NC',
                                       '14': 'DLY_EN_FFC', 'S1': 'FX_GND', 'S2': 'FX_GND'},
                                      **{str(i): 'NC' for i in range(15, 21)}),
      value='FX CTRL', fp='AUDIO_CTRL:GCT_FFC2B28-20-G', ref='J3', by='num')
supply(x, 'F4', 'FX_5V_IN', 'FX_+5V', 'FX_GND', 'D3')
x.add('Connector:TestPoint', {'1': 'FX_GND'}, value='FX_GND', fp=TP, prefix='TP')
pot(x, 'RV9', 'FXB_CV1', 'FX_GND', 'FX_+5V', 'slide', 'CHORUS')
onoff(x, 'S5', 'FXB_D1', 'FX_GND', 'FX_+5V', 'CHORUS D1')
onoff(x, 'S6', 'FXB_EN3', 'FX_GND', 'FX_+5V', 'CHORUS ON')
pot(x, 'RV10', 'DLY_TIME_FFC', 'FX_GND', '.DLY_TOP', 'rotary', 'TIME', val='10k C taper')
r(x, '.DLY_TOP', 'FX_+5V', '510')
pot(x, 'RV11', 'DLY_FB_FFC', 'FX_GND', 'FX_+5V', 'slide', 'FEEDBACK')
pot(x, 'RV12', 'DLY_MIX_FFC', 'FX_GND', 'FX_+5V', 'slide', 'DLY MIX')
onoff(x, 'S7', 'DLY_EN_FFC', 'FX_GND', 'FX_+5V', 'DELAY ON')
pot(x, 'RV13', 'REV_MIX_FFC', 'FX_GND', 'FX_+5V', 'slide', 'REV MIX')
onoff(x, 'S8', 'REV_EN_FFC', 'FX_GND', 'FX_+5V', 'REVERB ON')
for i in range(1, 5):
    x.add('Mechanical:MountingHole', {}, value='M2', fp=HOLE, ref='H%d' % i)

# one flag per supply net, stacked on its rail symbol
for s, flags in ((m, ['+5V', '-5V', 'DRV_+5V', 'DRV_-5V', 'GND']), (f, ['FILT_5V_IN', 'FILT_+5V', 'FX_GND']),
                 (x, ['FX_5V_IN', 'FX_+5V'])):
    for i, n in enumerate(flags):
        s.pwr_flag(n, 121.92 + 20.32 * i, 10.16)

sch.write(d, OUT)
# sch.py stamps the compute board's title block
for fn in [os.path.join(OUT, n) for n in os.listdir(OUT) if n.endswith('.kicad_sch')]:
    t = open(fn).read()
    t = t.replace('STM32H755BIT6 + XC7A100T-2FGG484 main compute board',
                  'passive control panel for the audio cards (MASTER J119, FX J125 / J126)')
    t = t.replace('generated, review before release', 'generated by gen/build.py, review before release')
    open(fn, 'w').write(t)

sf = os.path.join(OUT, PROJECT + '.kicad_sch')
rpt = os.path.join(OUT, 'gen', 'out', 'erc.rpt')
os.makedirs(os.path.dirname(rpt), exist_ok=True)
subprocess.run(['kicad-cli', 'sch', 'erc', '--severity-all', '-o', rpt, sf], check=False, capture_output=True)
net = os.path.join(OUT, 'gen', 'out', 'out.net')
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '-o', net, sf], check=True, capture_output=True)
nets, comps = netlist(net)
where = {(rf, p): n for n, nodes in nets.items() for rf, p in nodes}
bad = [(k, n, where.get(k)) for k, n in d.expect.items()
       if where.get(k) is None or where[k].split('/')[-1] != n.lstrip('.')]
print('components: %d, nets: %d, expected pins: %d, mismatches: %d %s' % (len(comps), len(nets), len(d.expect),
                                                                          len(bad), bad[:5]))
txt = open(rpt).read()
print('erc: %s' % dict(collections.Counter(re.findall(r'; (error|warning)', txt))))
