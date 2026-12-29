import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
import sch  # noqa: E402
from dcommon import C, FB, LED, R  # noqa: E402
import mklib  # noqa: E402
from sx import Q, dump, find, first, netlist, parse  # noqa: E402

# audio board v2 schematic generator: the v1 circuit (read from v1_netlist.xml) regrouped onto two cards,
# plus the v2 changes below. usage: build.py <out dir>
OUT = sys.argv[1]
PROJECT = 'AUDIO_BOARD'
# the circuit is handled in four blocks (the v1 cells); two blocks share each card
# card MASTER: drive + tremolo, then the master front end and outputs. card FX: filter, chorus, delay, reverb
CARD = {'MASTER': 'MASTER', 'DRIVE': 'MASTER', 'FILTER': 'FX', 'CHORUS': 'FX'}
CARDS = ['MASTER', 'FX']
PFX = {'MASTER': '', 'FX': 'FX_'}
V1PFX = ('', 'FILT_', 'FXA_', 'FXB_')          # supply net prefixes of the v1 cells
SHEET_BLOCK = {'/': 'MASTER', '/FRONTEND/': 'MASTER', '/OUTPUT_BUF/': 'MASTER', '/POWER/': 'MASTER',
               '/MASTER_FILTER/': 'FILTER', '/ANALOG_FILTER_CV/': 'FILTER',
               '/FX_CHAIN/': 'DRIVE', '/FX_CONTROL/': 'DRIVE', '/FX_CHORUS/': 'CHORUS'}
# C55 decouples +3V3, which only exists in the master block
BLOCK_OF = {'C55': 'MASTER'}
DIN_REF = {'MASTER': 'J101', 'FX': 'J102'}
DIN_FP = 'Connector_DIN:DIN41612_C_3x32_Male_Horizontal_THT'
UFL_FP = 'Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical'
FFC_FP = 'Connector_FFC-FPC:Hirose_FH12-%dS-0.5SH_1x%d-1MP_P0.50mm_Horizontal'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
SOIC8 = 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
SOIC16 = 'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm'
SOT23 = 'Package_TO_SOT_SMD:SOT-23'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1206 = 'Capacitor_SMD:C_1206_3216Metric'
R0603 = 'Resistor_SMD:R_0603_1608Metric'
R0402 = 'Resistor_SMD:R_0402_1005Metric'
TSSOP16 = 'Package_SO:TSSOP-16_4.4x5mm_P0.65mm'
TSSOP20 = 'Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm'
SOT235 = 'Package_TO_SOT_SMD:SOT-23-5'
FB0805 = 'Inductor_SMD:L_0805_2012Metric'

# v1 parts that are not carried over
POWER_KEEP = {'U22', 'C56', 'C57', 'D3', 'R13'}        # +3V3 for the master's i2c parts
DELETE = {
    'v1 M2 holes': ['H1', 'H2', 'H3', 'H4'],
    'audio links replaced by the per-card U.FL': ['J2', 'J3', 'J13', 'J14', 'J15', 'J16'],
    'inter-cell audio links': ['J9', 'J10', 'J11', 'J12', 'J18', 'J19', 'J20', 'J21'],
    'master to filter cv ffc': ['J22', 'J17'],
    'spi dacs with their vref and bulk caps': ['U7', 'C25', 'C54', 'U20', 'C50', 'C52', 'C53'],
    'spi panel cables (control is over the backplane i2c now)': ['J7', 'J8'],
}

# explicit net changes, (card, v1 net) -> v2 net. two v1 nets with one v2 name are a merge
RENAME = {
    # master audio input now arrives on the return U.FL
    ('MASTER', 'Net-(J2-In)'): 'IN_L',
    ('MASTER', 'Net-(J3-In)'): 'IN_R',
    # the vcf / vca block left the master: its input and output nets become one
    ('MASTER', '/FILT_L_IN'): 'FE_L',
    ('MASTER', '/FILT_L_OUT'): 'FE_L',
    ('MASTER', '/FILT_R_IN'): 'FE_R',
    ('MASTER', '/FILT_R_OUT'): 'FE_R',
    # J18 -> filter card -> J20 loop closed. R222 / R223 already bridge FE_x to FX_RET_x
    ('MASTER', '/FX_RET_L'): 'VOL_L',
    ('MASTER', '/VOL_L'): 'VOL_L',
    ('MASTER', '/FX_RET_R'): 'VOL_R',
    ('MASTER', '/VOL_R'): 'VOL_R',
    # filter card keeps the v1 order: vcf / vca block first, then the state variable filter
    ('FILTER', '/FILT_L_OUT'): 'AUDIO_L_IN',
    ('FILTER', '/MASTER_FILTER/AUDIO_L_IN'): 'AUDIO_L_IN',
    ('FILTER', '/FILT_R_OUT'): 'AUDIO_R_IN',
    ('FILTER', '/MASTER_FILTER/AUDIO_R_IN'): 'AUDIO_R_IN',
    # J22 to J17 link removed: the filter side takes the name of the master side
    ('FILTER', '/MASTER_FILTER/CV_CUTOFF'): 'MF_CV_CUTOFF',
    ('FILTER', '/MASTER_FILTER/CV_RES'): 'MF_CV_RES',
    # same names as the state variable filter's, or as a net still on the master
    ('FILTER', '/ANALOG_FILTER_CV/CV_CUTOFF'): 'VCF_CV_CUTOFF',
    ('FILTER', '/MODE_SEL'): 'VCF_MODE_SEL',
    # chorus fixes: stray ground on the U75 inputs, bbd bias name
    ('CHORUS', '/FX_CHORUS/GND'): 'FX_GND',
    ('CHORUS', '/FX_CHORUS/VGGB'): 'FXB_VGG',
    ('CHORUS', '/FX_CHORUS/FX_EN3'): 'FXB_EN3',
    # v1 left the chorus dry path (bypass input and dry mix resistor) on a net of its own: it is the input
    ('CHORUS', '/FX_CHORUS/CH_L_IN'): 'FXB_L_IN',
    ('CHORUS', '/FX_CHORUS/CH_R_IN'): 'FXB_R_IN',
    # new effects sit between the v1 output switch and the out U.FL: drive -> tremolo, chorus -> delay -> reverb
    ('DRIVE', 'FXA_L_OUT'): 'TREM_L_IN',
    ('DRIVE', 'FXA_R_OUT'): 'TREM_R_IN',
    ('CHORUS', 'FXB_L_OUT'): 'DLY_L_IN',
    ('CHORUS', 'FXB_R_OUT'): 'DLY_R_IN',
    # the v1 level vca in the drive stage used the tremolo's names
    ('DRIVE', '/FX_CHAIN/TREM_L'): 'DRV_VCA_L',
    ('DRIVE', '/FX_CHAIN/TREM_R'): 'DRV_VCA_R',
    # two cards: the filter and the chorus are on one board, so the filter output is the chorus input
    ('FILTER', '/MASTER_FILTER/AUDIO_L_OUT'): 'FXB_L_IN',
    ('FILTER', '/MASTER_FILTER/AUDIO_R_OUT'): 'FXB_R_IN',
}

# audio U.FL per card: (label, net), left then right. signal chain: master IN -> drive -> tremolo -> SEND ..
# coax .. fx IN -> filter -> chorus -> delay -> reverb -> fx OUT .. coax .. master RET -> front end ->
# outputs; master OUT carries the line outputs
UFL = {'MASTER': [('IN L', 'FXA_L_IN'), ('IN R', 'FXA_R_IN'), ('SEND L', 'FXA_L_OUT'), ('SEND R', 'FXA_R_OUT'),
                  ('RET L', 'IN_L'), ('RET R', 'IN_R'), ('OUT L', 'LINE_L'), ('OUT R', 'LINE_R')],
       'FX': [('IN L', 'FILT_L_IN'), ('IN R', 'FILT_R_IN'), ('OUT L', 'FXB_L_OUT'), ('OUT R', 'FXB_R_OUT')]}
UFL_REF = {'MASTER': 111, 'FX': 121}
# control ffcs per card: (reference, name, pins from 1). V5 / N5 / G are the card's rails
# the panel switches (_SW) go to the i2c expander's inputs; the circuits they used to drive take the expander's
# outputs instead (see i2c_master and i2c_fx)
CTRL = {'MASTER': [('J119', 'DRIVE CTRL', ['V5', 'N5', 'G', 'FXA_CV1', 'G', 'FXA_D1_SW', 'G', 'TREM_RATE_FFC',
                                           'TREM_DEPTH_FFC', 'TREM_EN_SW'])],
        'FX': [('J125', 'FILTER CTRL', ['V5', 'G', 'MF_CV_CUTOFF', 'VCF_CV_CUTOFF', 'MF_CV_RES', 'CV_VCA', 'CV_MOD',
                                        'MODE_A_SW', 'MODE_B_SW', 'VCF_MODE_SEL_SW', 'G'] + ['NC'] * 9),
               ('J126', 'FX CTRL', ['V5', 'G', 'FXB_CV1', 'FXB_D1_SW', 'FXB_EN3_SW', 'G', 'DLY_TIME_FFC', 'DLY_FB_FFC',
                                    'DLY_MIX_FFC', 'NC', 'REV_MIX_FFC', 'REV_EN_SW', 'NC', 'DLY_EN_SW'] + ['NC'] * 6)]}
# resistor ahead of each 5 V regulator, sized for the card's load (about 105 mA and 170 mA)
REG_DROP = {'MASTER': '27R 1W', 'FX': '22R 1W'}
# backplane pins used beyond +12V and ground: the fx card's digital parts run from the backplane +5V
# a25 / c25 are the backplane i2c (3.3 V, pulled up on the compute card), c15 the shared open drain alert
BP_EXTRA = {'FX': {'a30': 'FX_5V_BP_IN', 'c30': 'FX_5V_BP_IN', 'a25': 'FX_BP_SDA', 'c25': 'FX_BP_SCL',
                   'c15': 'FX_BP_ALERT_N'},
            'MASTER': {'a30': 'MASTER_5V_BP_IN', 'c30': 'MASTER_5V_BP_IN', 'a25': 'MASTER_BP_SDA',
                       'c25': 'MASTER_BP_SCL', 'c15': 'MASTER_BP_ALERT_N'}}
# cards whose digital +5V ferrite is part of the supply block (the master's came later and is added with its
# features, so that no reference already on the board moves)
DIGITAL = ('FX',)
# single pins that change net when the master's output features go in: the output resistors now feed the mute
# relays, and the output stage takes its input from the mono switch
PIN_NET = {('R80', '2'): 'LINE_L_DRV', ('R82', '2'): 'LINE_R_DRV', ('R81', '2'): 'HP_L_DRV',
           ('R83', '2'): 'HP_R_DRV', ('U80', '3'): 'OB_L_IN', ('U80', '5'): 'OB_R_IN'}
NOTES = {
    'MASTER': 'master card: IN U.FL -> drive stage (x10, level vca FXA_CV1, bypass FXA_D1) -> tremolo -> SEND U.FL. '
              'RET U.FL -> input filter / buffer -> mono switch -> output buffer -> mute relays -> jacks and OUT U.FL. '
              'MUTE, MONO and TREM_EN are set over the backplane i2c (TCA9535 0x21), the J119 pots are read back by '
              'an ADS7828 at 0x48',
    'FX': 'fx card: IN U.FL -> vcf / vca (LM13700) -> state variable filter -> bbd chorus (enables FXB_D1 left / '
          'FXB_EN3 right) -> delay -> reverb -> OUT U.FL. filter controls on J125, the others on J126. the switches '
          'are read and the enables set over the backplane i2c (TCA9535 0x22), the pots read back by ADS7828 0x49 / '
          '0x4A',
}


def natural(ref):
    m = re.match(r'([A-Za-z#]+)(\d+)', ref)
    return (m.group(1), int(m.group(2)))


def rails(card):
    p = PFX[card]
    return {'G': p + 'GND', 'V5': p + '+5V', 'N5': p + '-5V', 'V12': p + '12V', 'VIN': p + '12V_IN',
            'RAW': p + '-5V_RAW', 'REG': p + '12V_REG', 'VD': p + '+5VD'}


def supply_of(net):
    # which supply a v1 net is, whichever cell it was on
    for k in ('GND', '+5V', '-5V'):
        if net in [p + k for p in V1PFX]:
            return k
    return None


def v2net(block, net):
    k = supply_of(net)
    if k:
        return PFX[CARD[block]] + k
    if (block, net) in RENAME:
        return RENAME[(block, net)]
    if net.startswith('unconnected-'):
        return 'NC'
    m = re.match(r'Net-\((\w+)-(.+)\)$', net)
    if m:
        return '.%s_%s' % (m.group(1), m.group(2).replace('Pad', '').replace('+', 'P').replace('-', 'N'))
    return net.split('/')[-1]


def placed(ref):
    # v1 left some units of multi-unit parts off the sheet: keep the same set
    node = sch.flat(*v1[ref]['lib'].split(':', 1))
    us = [u for u in sch.nunits(node) if any(q['num'] in v1[ref]['pins'] for q in sch.geom(node, u)[0])]
    if us != sch.nunits(node):
        unplaced[ref] = [u for u in sch.nunits(node) if u not in us]
    return us


unplaced = {}

# the v1 circuit
root = ET.parse(os.path.join(HERE, 'v1_netlist.xml')).getroot()
v1 = {}
for c in root.find('components'):
    ls = c.find('libsource')
    v1[c.get('ref')] = dict(value=c.findtext('value'), fp=c.findtext('footprint') or '',
                            lib='%s:%s' % (ls.get('lib'), ls.get('part')),
                            sheet=c.find('sheetpath').get('names'), pins={})
for n in root.find('nets'):
    for node in n:
        v1[node.get('ref')]['pins'][node.get('pin')] = n.get('name')

dropped = {r: why for why, refs in DELETE.items() for r in refs}
for r, c in v1.items():
    if c['sheet'] == '/POWER/' and r not in POWER_KEEP:
        dropped[r] = 'v1 power sheet'
block_of = {r: BLOCK_OF.get(r, SHEET_BLOCK[c['sheet']]) for r, c in v1.items() if r not in dropped}
card_of = {r: CARD[k] for r, k in block_of.items()}

# v2 pin maps, and a guard against two v1 nets sharing a v2 name by accident
pins = {}
origin = collections.defaultdict(set)
for r, block in block_of.items():
    pins[r] = {}
    for p, net in v1[r]['pins'].items():
        new = PIN_NET.get((r, p), v2net(block, net))
        pins[r][p] = new
        if new != 'NC' and not supply_of(net) and (block, net) not in RENAME and (r, p) not in PIN_NET:
            origin[(CARD[block], new)].add(net)
clash = {k: v for k, v in origin.items() if len(v) > 1}
assert not clash, clash

# project symbols, written fresh next to the output: the 1/4 inch jack (from the project library, else from
# the v1 root sheet) and the reverb module. footprints come from AUDIO_BOARD.pretty beside this directory
libpath = os.path.join(OUT, PROJECT + '.kicad_sym')
src = os.path.join(HERE, '..', PROJECT + '.kicad_sym')
if os.path.exists(src):
    jack = [s for s in find(parse(open(src).read()), 'symbol') if s[1] == 'ACJS-MHOM'][0]
else:
    old = parse(open(os.path.join(HERE, '..', PROJECT + '.kicad_sch')).read())
    jack = [s for s in find(first(old, 'lib_symbols'), 'symbol') if s[1] == 'ACJS-MHOM:ACJS-MHOM'][0]
    jack[1] = Q('ACJS-MHOM')
# pin functions as described for the module (1, 2 supply; 3 input; 4 signal ground; 5, 6 outputs). which of
# pins 1 and 2 is +5V was not confirmed from a datasheet
reverb = mklib.symbol('BTDR-2H', 'U', 'AUDIO_BOARD:Reverb_BTDR-2H',
                      left=[('3', 'IN', 'passive')], right=[('5', 'OUT1', 'passive'), ('6', 'OUT2', 'passive')],
                      top=[('1', '+5V', 'power_in')], bottom=[('2', 'GND', 'power_in'), ('4', 'SGND', 'power_in')],
                      desc='Accutronics / Belton BTDR-2H digital reverb module, mono in, stereo out. verify pinout')
# TI ADS7828 (SBAS181C): 8 channel 12 bit i2c adc, internal 2.5 V reference on REFIN / REFOUT, address 10010 A1 A0
ads7828 = mklib.symbol('ADS7828', 'U', TSSOP16,
                       left=[(str(k + 1), 'CH%d' % k, 'input') for k in range(8)] + [('11', 'COM', 'input')],
                       right=[('15', 'SDA', 'bidirectional'), ('14', 'SCL', 'input'), ('12', 'A0', 'input'),
                              ('13', 'A1', 'input'), ('10', 'REFIN/REFOUT', 'passive')],
                       top=[('16', '+VDD', 'power_in')], bottom=[('9', 'GND', 'power_in')],
                       desc='TI ADS7828 8 channel 12 bit I2C ADC, internal 2.5 V reference (SBAS181C)')
open(libpath, 'w').write(dump(['kicad_symbol_lib', ['version', 20251024], ['generator', Q('kicad_symbol_editor')],
                               ['generator_version', Q('10.0')], jack, reverb, ads7828]) + '\n')
sch.LIBS['ACJS-MHOM'] = sch.LIBS['AUDIO_BOARD'] = libpath
LIBROW = '\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s") (options "") (descr "audio board custom %s"))\n'
open(os.path.join(OUT, 'sym-lib-table'), 'w').write(
    '(sym_lib_table\n\t(version 7)\n' + LIBROW % ('ACJS-MHOM', PROJECT + '.kicad_sym', 'symbols')
    + LIBROW % (PROJECT, PROJECT + '.kicad_sym', 'symbols') + ')\n')
open(os.path.join(OUT, 'fp-lib-table'), 'w').write(
    '(fp_lib_table\n\t(version 7)\n' + LIBROW % (PROJECT, PROJECT + '.pretty', 'footprints') + ')\n')
if not os.path.samefile(OUT, os.path.join(HERE, '..')):
    shutil.copytree(os.path.join(HERE, '..', PROJECT + '.pretty'), os.path.join(OUT, PROJECT + '.pretty'),
                    dirs_exist_ok=True)

RAILS = ['+3V3', 'FX_+3V3', 'FX_+3V3_ADC', 'FX_+5VD', 'MASTER_+5VD'] + [rails(c)[k] for c in CARDS for k in ('G', 'V5', 'N5', 'V12', 'REG') if rails(c)[k] != 'GND']
d = sch.Design(PROJECT, RAILS)
d.used_refs |= set(v1)
# root uuid: the project file's, else the existing root schematic's. an all-zero uuid in the project
# file is a placeholder, and a root sheet written with it exports an empty netlist
NIL = '00000000-0000-0000-0000-000000000000'
try:
    uid = json.load(open(os.path.join(OUT, PROJECT + '.kicad_pro')))['schematic']['top_level_sheets'][0]['uuid']
except (OSError, KeyError, IndexError):
    uid = NIL
if uid == NIL:
    try:
        uid = first(parse(open(os.path.join(HERE, '..', PROJECT + '.kicad_sch')).read()), 'uuid')[1]
    except OSError:
        uid = sch.U('root/' + PROJECT)
d.root_uuid = str(uid)

added = collections.defaultdict(list)
sheets = {}
decoupled = []
ANALOG = ('OPA1678', 'LM13700', '4052', '4053', 'MN3207', 'MN3101')


def supply(s, card):
    # +12V from the backplane -> ferrite -> dropper resistor -> 5 V regulator -> charge pump for -5V
    n = rails(card)
    g, v5 = n['G'], n['V5']
    bp = {'%s%d' % (r, k): 'NC' for r in 'abc' for k in range(1, 33)}
    for r in 'abc':
        for k in (1, 2):
            bp['%s%d' % (r, k)] = n['VIN']
        for k in (3, 32):
            bp['%s%d' % (r, k)] = g
    for k in range(4, 32, 2):
        bp['b%d' % k] = g
    # card present: tied to ground on the card, read by the expander on the backplane
    bp['c29'] = g
    bp.update(BP_EXTRA.get(card, {}))
    s.add('Connector:DIN41612_03x32_C_Split', bp, value='BACKPLANE', fp=DIN_FP, ref=DIN_REF[card])
    FB(s, n['VIN'], n['V12'], fp=FB0805)
    C(s, n['V12'], g, '10uF 25V', fp=C1206)
    C(s, n['V12'], g, '100nF 50V', fp=C0603)
    # the resistor takes about 3 to 4 V at the card's load, so that much less is burnt in the regulator
    s.add('Device:R_Small', {'1': n['V12'], '2': n['REG']}, value=REG_DROP[card],
          fp='Resistor_SMD:R_2512_6332Metric', prefix='R')
    C(s, n['REG'], g, '10uF 25V', fp=C1206)
    s.add('Regulator_Linear:L7805', {'1': n['REG'], '2': g, '3': v5}, value='L78M05CDT',
          fp='Package_TO_SOT_SMD:TO-252-2', prefix='U')
    C(s, v5, g, '10uF', fp=C1206)
    C(s, v5, g, '100nF', fp=C0603)
    # the pump and its capacitors are v1 U1, C2 (flying), C20 (input), C3 and C21 (output)
    # v1 C1 (input bulk) is not copied: the regulator's output capacitor is on the same net
    pump = {'+5V': v5, 'GND': g, '-5V': n['RAW'], 'Net-(U1-CAP+)': '.PUMP_CAP+', 'Net-(U1-CAP-)': '.PUMP_CAP-'}
    for ref in ('U1', 'C2', 'C20', 'C3', 'C21'):
        c = v1[ref]
        s.add(c['lib'], {p: pump.get(net, 'NC') for p, net in c['pins'].items()}, value=c['value'], fp=c['fp'],
              prefix=ref[0], by='num')
    FB(s, n['RAW'], n['N5'], fp=FB0805)
    C(s, n['N5'], g, '10uF', fp=C0805)
    R(s, v5, '.PWR_LED', '1.5k', fp=R0603)
    LED(s, g, '.PWR_LED', 'GREEN')
    flags = ['G', 'V12', 'N5', 'REG']
    if card in DIGITAL:
        # digital +5V for the delay chips and the reverb module
        FB(s, PFX[card] + '5V_BP_IN', n['VD'], fp=FB0805)
        flags.append('VD')
    for i, k in enumerate(flags):
        s.pwr_flag(n[k], 330.2 + 12.7 * i, 12.7)


for card in CARDS:
    n = rails(card)
    s = d.sheet(card, card.lower() + ' card', width=420)
    sheets[card] = s
    s.note(NOTES[card])
    s.note('rails: %s -> ferrite -> %s -> L78M05 -> %s -> LTC660 -> ferrite -> %s. this card shares no net with the '
           'other' % (n['VIN'], REG_DROP[card], n['V5'], n['N5']))
    before = set(d.used_refs)
    supply(s, card)
    for i, (lab, net) in enumerate(UFL[card]):
        s.add('Connector:Conn_Coaxial_Small', {'1': net, '2': n['G']}, value=lab, fp=UFL_FP,
              ref='J%d' % (UFL_REF[card] + i))
    for ref, name, ctl in CTRL[card]:
        ctl = [n.get(x, x) for x in ctl]
        s.add('Connector_Generic:Conn_01x%02d' % len(ctl), {str(i + 1): x for i, x in enumerate(ctl)},
              value=name, fp=FFC_FP % (len(ctl), len(ctl)), ref=ref)
    for _ in range(4):
        s.add('Mechanical:MountingHole_Pad', {'1': n['G']}, value='M3',
              fp='MountingHole:MountingHole_3.2mm_M3_Pad_Via', prefix='H')
    added[card] = sorted((r for r in d.used_refs - before if r[0] != '#'), key=natural)
    for r in added[card]:
        card_of[r] = card
    # the v1 parts of this card, grouped by their v1 sheet
    for r in sorted((r for r in pins if card_of[r] == card), key=lambda r: (v1[r]['sheet'], natural(r))):
        s.add(v1[r]['lib'], pins[r], value=v1[r]['value'], fp=v1[r]['fp'], ref=r, by='num', units=placed(r))
    # every analog ic gets a 100nF on each rail it uses. v1 had fewer caps than ics on some rails (and the
    # master's were on the deleted power sheet): the ics left over get a new one, named in a field for pcb.py
    mine = sorted((r for r in pins if card_of[r] == card), key=natural)
    for rail in (n['V5'], n['N5']):
        ics = [r for r in mine if v1[r]['lib'].split(':')[1] in ANALOG and rail in pins[r].values()]
        have = [r for r in mine if v1[r]['value'] == '100nF' and set(pins[r].values()) == {rail, n['G']}]
        for ic in ics[len(have):]:
            c = C(s, rail, n['G'], '100nF', fp=C0603, props={'Decouples': ic})
            card_of[c] = card
            decoupled.append('%s -> %s %s' % (c, ic, rail))

# ---- effects added in v2: tremolo on the drive card, delay and reverb on the chorus card ----
# they are added after every card's existing parts so that no existing reference moves


class Fx:
    # the parts of one effect on a card's sheet, references counted up from base
    def __init__(self, card, base):
        self.s, self.card, self.base = sheets[card], card, base
        self.rfp, self.cfp, self.back = R0603, C0603, {}
        n = rails(card)
        self.g, self.v5, self.n5 = n['G'], n['V5'], n['N5']
        self.count = collections.Counter()
        self.refs = []

    def ref(self, prefix):
        r = '%s%d' % (prefix, self.base + self.count[prefix])
        self.count[prefix] += 1
        assert r not in d.used_refs, r
        card_of[r] = self.card
        self.refs.append(r)
        return r

    def r(self, a, b, val, **kw):
        return R(self.s, a, b, val, fp=self.rfp, ref=self.ref('R'), **kw)

    def c(self, a, b, val, fp=None, **kw):
        return C(self.s, a, b, val, fp=fp or self.cfp, ref=self.ref('C'), **kw)

    def decouple(self, ic, *nets, val='100nF', fp=None):
        for net in nets:
            self.c(net, self.g, val, fp=fp, props=dict(self.back, Decouples=ic))

    def opamp(self, a, b=None):
        # OPA1678, each half (plus, minus, out). an unused half is parked as a follower on ground
        ref = self.ref('U')
        b = b or (self.g, '.%s_SPARE' % ref, '.%s_SPARE' % ref)
        self.s.add('Amplifier_Operational:OPA1678', {'3': a[0], '2': a[1], '1': a[2], '5': b[0], '6': b[1],
                                                     '7': b[2], '8': self.v5, '4': self.n5},
                   value='OPA1678', fp=SOIC8, ref=ref, by='num')
        self.decouple(ref, self.v5, self.n5)
        return ref

    def ota(self, a, b):
        # LM13700, each half (plus, minus, out, bias current pin, diode pin). its buffers are not used
        ref = self.ref('U')
        self.s.add('Amplifier_Operational:LM13700',
                   {'3': a[0], '4': a[1], '5': a[2], '1': a[3], '2': a[4], '7': 'NC', '8': 'NC',
                    '14': b[0], '13': b[1], '12': b[2], '16': b[3], '15': b[4], '10': 'NC', '9': 'NC',
                    '11': self.v5, '6': self.n5}, value='LM13700', fp=SOIC16, ref=ref, by='num')
        self.decouple(ref, self.v5, self.n5)
        return ref

    def switch(self, sel, x, y):
        # 4053 sections x and y as (off input, on input, common), both driven by sel; section z unused
        ref = self.ref('U')
        self.s.add('4xxx:4053', {'12': x[0], '13': x[1], '14': x[2], '2': y[0], '1': y[1], '15': y[2],
                                 '5': 'NC', '3': 'NC', '4': 'NC', '11': sel, '10': sel, '9': self.g,
                                 '6': self.g, '16': self.v5, '8': self.g, '7': self.n5},
                   value='4053', fp=SOIC16, ref=ref, by='num')
        self.decouple(ref, self.v5, self.n5)
        return ref

    def bjt(self, part, b, e, c):
        return self.s.add('Transistor_BJT:' + part, {'1': b, '2': e, '3': c}, value=part, fp=SOT23,
                          ref=self.ref('Q'), by='num')

    def source(self, ctl, nodes, rf, rs, rs2=None):
        # control voltage -> ota bias current, exact from 0 V. the control's 100k ends on the op-amp's
        # virtual ground (so the pin sees 1k + 100k to ground); that current returns through rf from the pnp
        # emitter, which the op-amp pulls to -v x rf / 100k. emitter current = v / 100k x (1 + rf / rs) into
        # nodes[0]. a second pnp on the same base with rs2 = rf || rs gives the same current into nodes[1]
        # the diode closes the loop when the control sits at 0 V, so the pnp is simply off
        # returns the op-amp half for the caller to place
        p = nodes[0].replace('_ABC', '_')
        self.r(ctl, p + 'VI_N', '100k')
        self.r(p + 'VI_N', p + 'VI_E', rf)
        self.r(p + 'VI_E', self.g, rs)
        self.bjt('MMBT3906', p + 'VI_B', p + 'VI_E', nodes[0])
        if len(nodes) > 1:
            self.r(nodes[1].replace('_ABC', '_VI_E'), self.g, rs2)
            self.bjt('MMBT3906', p + 'VI_B', nodes[1].replace('_ABC', '_VI_E'), nodes[1])
        self.s.add('Diode:1N4148WS', {'1': p + 'VI_N', '2': p + 'VI_B'}, value='1N4148WS',
                   fp='Diode_SMD:D_SOD-323', ref=self.ref('D'), by='num')
        return (self.g, p + 'VI_N', p + 'VI_B')

    def control(self, name, pulldown=True, sw=None, drv=None):
        # control input from the ffc: 100k pull-down (defined when unplugged), then 1k / 100nF. inputs that
        # end on a 100k into a virtual ground need no separate pull-down. for the i2c switched enables the
        # pull-down sits on the panel switch line (sw) and the 1k is fed from the expander side (drv)
        sw = sw or name + '_FFC'
        drv = drv or sw
        if pulldown:
            self.r(sw, self.g, '100k', props=self.back)
        self.r(drv, name, '1k', props=self.back)
        self.c(name, self.g, '100nF', props=self.back)

    def vca_in(self, sig, node, other, diode, rin, rd):
        # linearised ota input: signal current through rin into one input, both inputs 1k to ground, the
        # diode pair biased from +5V through rd
        self.r(sig, node, rin)
        self.r(node, self.g, '1k')
        self.r(other, self.g, '1k')
        self.r(self.v5, diode, rd)


def tremolo():
    f = Fx('MASTER', 800)
    g = f.g
    f.s.note('TREMOLO: drive out (TREM_x_IN) -> LM13700 vca with linearising diodes -> op-amp i-to-v (TREM_x_WET) -> '
             '4053 dry / tremolo -> out U.FL. TREM_EN high = tremolo in (pulled down = bypass)')
    f.s.note('TREMOLO lfo: ota integrator + schmitt, triangle about +/-2 V. TREM_RATE 0..5 V = about 0.5..12 Hz. '
             'TREM_DEPTH 0..5 V scales the triangle (second ota) onto TREM_MOD, which sets both vca bias currents: '
             '0 V = unity gain, no modulation; 5 V = about +/-75 %')
    f.s.note('TREMOLO inputs: TREM_RATE and TREM_DEPTH are 0..5 V, rising = faster / deeper, linear from 0 V, '
             '101k to ground. TREM_EN comes from the i2c expander through a 5 V buffer (TREM_EN_DRV); the panel switch '
             '(TREM_EN_SW, 100k pull-down) is only read by the expander')
    f.control('TREM_RATE', False)
    f.control('TREM_DEPTH', False)
    f.control('TREM_EN', sw='TREM_EN_SW', drv='TREM_EN_DRV')
    # lfo. schmitt thresholds +/-(10k / 22k) of the op-amp swing; integrator slope = 0.67 x bias current / 1uF
    # bias current: 3.8 V / 680k floor (0.5 Hz) plus TREM_RATE / 101k x (1 + 30k / 16k) = 142 uA at 5 V (12.8 Hz)
    f.r('TREM_LFO_SQ', '.TREM_LFO_N', '100k')
    f.r('.TREM_LFO_N', g, '1k')
    f.c('.TREM_LFO_INT', g, '1uF')
    f.r('TREM_LFO_TRI', '.TREM_LFO_ST', '10k')
    f.r('.TREM_LFO_ST', 'TREM_LFO_SQ', '22k')
    f.r(g, '.TREM_RATE_ABC', '680k')
    rate = f.source('TREM_RATE', ['.TREM_RATE_ABC'], '30k', '16k')
    # depth: triangle cut to +/-24 mV into the second ota, bias TREM_DEPTH / 101k x 2 = 0.1 mA at 5 V, output current
    # into 68k = up to +/-2.9 V on TREM_MOD
    f.r('TREM_LFO_TRI', '.TREM_DEP_P', '82k')
    f.r('.TREM_DEP_P', g, '1k')
    depth = f.source('TREM_DEPTH', ['.TREM_DEP_ABC'], '10k', '10k')
    f.r('.TREM_MOD_SUM', 'TREM_MOD', '68k')
    f.c('.TREM_MOD_SUM', 'TREM_MOD', '10nF')
    f.ota((g, '.TREM_LFO_N', '.TREM_LFO_INT', '.TREM_RATE_ABC', 'NC'),
          ('.TREM_DEP_P', g, '.TREM_MOD_SUM', '.TREM_DEP_ABC', 'NC'))
    f.opamp(('.TREM_LFO_INT', 'TREM_LFO_TRI', 'TREM_LFO_TRI'), ('.TREM_LFO_ST', g, 'TREM_LFO_SQ'))
    f.opamp((g, '.TREM_MOD_SUM', 'TREM_MOD'))
    f.opamp(rate, depth)
    # vca per channel: diode current 1 mA (3.9k), bias current (TREM_MOD + 3.8 V) / 15k = 0.25 mA at rest
    # gain = 0.475 x 43k / 10.5k x 2 x 0.25 mA / 1 mA = 1
    half = []
    for ch in 'LR':
        p = '.TREM_%s_' % ch
        f.vca_in('TREM_%s_IN' % ch, p + 'N', p + 'P', p + 'D', '10k', '3.9k')
        f.r('TREM_MOD', p + 'ABC', '15k')
        f.r(p + 'SUM', 'TREM_%s_WET' % ch, '43k')
        f.c(p + 'SUM', 'TREM_%s_WET' % ch, '100pF')
        half.append((p + 'P', p + 'N', p + 'SUM', p + 'ABC', p + 'D'))
    f.ota(*half)
    f.opamp((g, '.TREM_L_SUM', 'TREM_L_WET'), (g, '.TREM_R_SUM', 'TREM_R_WET'))
    f.switch('TREM_EN', ('TREM_L_IN', 'TREM_L_WET', 'FXA_L_OUT'), ('TREM_R_IN', 'TREM_R_WET', 'FXA_R_OUT'))
    return f.refs


def delay():
    f = Fx('FX', 300)
    g, vd = f.g, 'FX_+5VD'
    f.s.note('DELAY: chorus out (DLY_x_IN) -> PT2399 echo (in / out filters about 9.5 kHz) -> wet. dry + wet x DLY_MIX '
             '-> mixer (DLY_x_MIX) -> 4053 dry / delay -> REV_x_IN. DLY_EN high = delay in (pulled down = bypass)')
    f.s.note('DELAY inputs: DLY_TIME 0..5 V = about 45..480 ms, rising = longer, not linear (the pin 6 current falls '
             'linearly: 2.5 V = 60 ms, 4 V = 100 ms, 4.5 V = 190 ms, above 4.8 V = 480 ms), 101k to 0.4 V. '
             'DLY_FB 0..5 V = repeats, none to about unity; DLY_MIX 0..5 V = wet level, none to about dry level; '
             'both linear from 0 V, 101k to ground. DLY_EN comes from the i2c expander (DLY_EN_DRV), the panel switch DLY_EN_SW (100k pull-down) is read by it. '
             'the digital parts run from '
             'FX_+5VD (backplane +5V through a ferrite)')
    for name in ('DLY_TIME', 'DLY_FB', 'DLY_MIX'):
        f.control(name, False)
    f.control('DLY_EN', sw='DLY_EN_SW', drv='DLY_EN_DRV')
    # the v1 chorus enables get the same pull-down
    f.r('FXB_D1', g, '100k')
    f.r('FXB_EN3', g, '100k')
    # delay time: each sink's op-amp holds its inverting node at 0.357 V (130k / 10k from +5V). that node
    # sees the emitter resistor through 16k and DLY_TIME through 200k, so the emitter voltage is
    # 0.386 V - 0.08 x DLY_TIME: 1.75 mA out of pin 6 at 0 V, nothing above 4.8 V
    f.r(f.v5, '.DLY_TIME_SET', '130k')
    f.r('.DLY_TIME_SET', g, '10k')
    f.c('.DLY_TIME_SET', g, '100nF')
    fb = f.source('DLY_FB', ['.DLY_L_FB_ABC', '.DLY_R_FB_ABC'], '30k', '10k', '7.5k')
    mx = f.source('DLY_MIX', ['.DLY_L_MX_ABC', '.DLY_R_MX_ABC'], '30k', '10k', '7.5k')
    f.opamp(fb, mx)
    sink, mix = [], []
    for ch in 'LR':
        p = '.DLY_%s_' % ch
        dry, wet, out = 'DLY_%s_IN' % ch, 'DLY_%s_WET' % ch, 'DLY_%s_MIX' % ch
        u = f.s.add('Audio:PT2399', {'1': vd, '2': p + 'REF', '3': g, '4': g, '5': 'NC', '6': p + 'VCO',
                                     '7': p + 'CC1', '8': p + 'CC0', '9': p + 'MOD_O', '10': p + 'MOD_I',
                                     '11': p + 'DEM_I', '12': p + 'DEM_O', '13': p + 'F2_I', '14': p + 'F2_O',
                                     '15': p + 'F1_O', '16': p + 'F1_I'},
                    value='PT2399', fp=SOIC16, ref=f.ref('U'), by='num')
        f.decouple(u, vd, val='10uF', fp=C0805)
        f.decouple(u, vd)
        f.c(p + 'REF', g, '47uF', fp=C1206)
        f.c(p + 'CC1', g, '82nF')
        f.c(p + 'CC0', g, '82nF')
        f.c(p + 'MOD_O', p + 'MOD_I', '3.9nF')
        f.c(p + 'DEM_I', p + 'DEM_O', '3.9nF')
        # input filter: multiple-feedback low-pass, 22k / 22k, 2.2nF / 270pF = 9.4 kHz. dry enters at half gain
        # (43k) for headroom, the feedback vca's output (across 100k) through 22k
        f.c(dry, p + 'INC', '1uF')
        f.r(p + 'INC', p + 'F1_A', '43k')
        f.r(p + 'F1_A', p + 'F1_O', '22k')
        f.r(p + 'F1_A', p + 'F1_I', '22k')
        f.c(p + 'F1_A', g, '2.2nF')
        f.c(p + 'F1_O', p + 'F1_I', '270pF')
        f.r(p + 'FB', g, '100k')
        f.c(p + 'FB', p + 'FBC', '1uF')
        f.r(p + 'FBC', p + 'F1_A', '22k')
        # output filter: 10k / 10k / 10k, 4.7nF / 560pF = 9.8 kHz, then ac coupling
        f.r(p + 'DEM_O', p + 'F2_A', '10k')
        f.r(p + 'F2_A', p + 'F2_I', '10k')
        f.r(p + 'F2_A', p + 'F2_O', '10k')
        f.c(p + 'F2_A', g, '4.7nF')
        f.c(p + 'F2_O', p + 'F2_I', '560pF')
        f.c(p + 'F2_O', wet, '10uF', fp=C0805)
        # pin 6: 39k to ground (longest delay) in parallel with the sink through 1k. even with the transistor
        # shorted the pin sees 1k + 220R, above the 1k latch-up limit
        f.r(p + 'VCO', g, '39k')
        f.r(p + 'VCO', p + 'SINK', '1k')
        f.bjt('MMBT3904', p + 'BASE', p + 'RE', p + 'SINK')
        f.r(p + 'RE', g, '220R')
        f.r(p + 'DRV', p + 'BASE', '1k')
        f.r(p + 'RE', p + 'TN', '16k')
        f.r('DLY_TIME', p + 'TN', '200k')
        f.c(p + 'DRV', p + 'TN', '100pF')
        sink.append(('.DLY_TIME_SET', p + 'TN', p + 'DRV'))
        # vcas: diode current 0.42 mA (10k), bias up to 0.2 mA from the two sources above
        # feedback: 6.8k in, loop gain up to about 1.0. mix: 9.1k in, into the 47k mixer, wet up to dry level
        f.vca_in(wet, p + 'FB_N', p + 'FB_P', p + 'FB_D', '6.8k', '10k')
        f.vca_in(wet, p + 'MX_P', p + 'MX_N', p + 'MX_D', '9.1k', '10k')
        f.ota((p + 'FB_P', p + 'FB_N', p + 'FB', p + 'FB_ABC', p + 'FB_D'),
              (p + 'MX_P', p + 'MX_N', p + 'SUM', p + 'MX_ABC', p + 'MX_D'))
        f.r(dry, p + 'SUM', '47k')
        f.r(p + 'SUM', out, '47k')
        f.c(p + 'SUM', out, '47pF')
        mix.append((g, p + 'SUM', out))
    f.opamp(*sink)
    f.opamp(*mix)
    f.switch('DLY_EN', ('DLY_L_IN', 'DLY_L_MIX', 'REV_L_IN'), ('DLY_R_IN', 'DLY_R_MIX', 'REV_R_IN'))
    return f.refs


def reverb():
    f = Fx('FX', 400)
    g, vd = f.g, 'FX_+5VD'
    f.s.note('REVERB: (REV_L_IN + REV_R_IN) / 2 -> BTDR-2H module (VERIFY PINOUT: pins 1 / 2 supply order and the '
             'footprint are not from a datasheet) -> followers -> LM13700 vca per side x REV_MIX -> mixed with dry '
             '(REV_x_MIX) -> 4053 dry / reverb -> out U.FL. REV_MIX 0..5 V = wet level, none to about dry level, linear '
             'from 0 V, 101k to ground. REV_EN is logic, high = reverb in, from the i2c expander (REV_EN_DRV); the '
             'panel switch REV_EN_SW (100k pull-down) is read by the expander')
    f.control('REV_MIX', False)
    f.control('REV_EN', sw='REV_EN_SW', drv='REV_EN_DRV')
    # send: inverting sum at half gain keeps the module under its 1.5 V peak input
    f.r('REV_L_IN', '.REV_SEND_N', '20k')
    f.r('REV_R_IN', '.REV_SEND_N', '20k')
    f.r('.REV_SEND_N', '.REV_SEND', '10k')
    f.c('.REV_SEND_N', '.REV_SEND', '470pF')
    f.c('.REV_SEND', '.REV_MOD_IN', '1uF')
    f.opamp((g, '.REV_SEND_N', '.REV_SEND'), f.source('REV_MIX', ['.REV_L_ABC', '.REV_R_ABC'], '30k', '10k', '7.5k'))
    u = f.s.add('AUDIO_BOARD:BTDR-2H', {'1': vd, '2': g, '3': '.REV_MOD_IN', '4': g, '5': '.REV_MOD_O1',
                                        '6': '.REV_MOD_O2'},
                value='BTDR-2H verify pinout', fp='AUDIO_BOARD:Reverb_BTDR-2H', ref=f.ref('U'), by='num')
    f.decouple(u, vd, val='10uF', fp=C0805)
    f.decouple(u, vd)
    buf, half, mix = [], [], []
    for ch, o in (('L', '.REV_MOD_O1'), ('R', '.REV_MOD_O2')):
        p = '.REV_%s_' % ch
        dry, wet, out = 'REV_%s_IN' % ch, 'REV_%s_WET' % ch, 'REV_%s_MIX' % ch
        # the module's outputs are high impedance: couple into a follower
        f.c(o, p + 'BUF', '1uF')
        f.r(p + 'BUF', g, '1M')
        buf.append((p + 'BUF', wet, wet))
        f.vca_in(wet, p + 'P', p + 'N', p + 'D', '13k', '10k')
        half.append((p + 'P', p + 'N', p + 'SUM', p + 'ABC', p + 'D'))
        f.r(dry, p + 'SUM', '47k')
        f.r(p + 'SUM', out, '47k')
        f.c(p + 'SUM', out, '47pF')
        mix.append((g, p + 'SUM', out))
    f.opamp(*buf)
    f.ota(*half)
    f.opamp(*mix)
    f.switch('REV_EN', ('REV_L_IN', 'REV_L_MIX', 'FXB_L_OUT'), ('REV_R_IN', 'REV_R_MIX', 'FXB_R_OUT'))
    return f.refs


effects = {'tremolo': tremolo(), 'delay': delay(), 'reverb': reverb()}


def master_supply():
    # digital +5V for the meters, clip leds and relay coils: backplane +5V through a ferrite, kept off the
    # analog regulator
    f = Fx('MASTER', 990)
    f.s.add('Device:FerriteBead_Small', {'1': 'MASTER_5V_BP_IN', '2': 'MASTER_+5VD'}, value='600R@100MHz',
            fp=FB0805, ref=f.ref('FB'))
    f.c('MASTER_+5VD', f.g, '10uF', fp=C0805)
    f.c('MASTER_+5VD', f.g, '100nF')
    f.s.pwr_flag('MASTER_+5VD', 330.2 + 12.7 * 5, 12.7)
    return f.refs


def mono():
    # mono: (L + R) / 2 from two inverting stages, switched in ahead of the output stage by a 4053. the panel
    # line drives an npn, so 3.3 V logic is enough; its collector selects the switch input (low = mono)
    f = Fx('MASTER', 900)
    g = f.g
    f.s.note('MONO: (VOL_L + VOL_R) / 2 (two inverting stages, unity overall) -> 4053 ahead of the output stage. '
             'MONO_IO is logic from the i2c expander, high = mono, 100k pull-down (stereo until set); an npn turns it '
             'into the 4053 select, so 3.3 V logic is enough')
    f.control('MONO', sw='MONO_IO')
    f.r('MONO', '.MONO_B', '10k')
    f.r('.MONO_B', g, '100k')
    f.bjt('MMBT3904', '.MONO_B', g, 'MONO_SEL_N')
    f.r(f.v5, 'MONO_SEL_N', '10k')
    f.r('VOL_L', '.MONO_SUMN', '20k')
    f.r('VOL_R', '.MONO_SUMN', '20k')
    f.r('.MONO_SUMN', '.MONO_INV', '10k')
    f.c('.MONO_SUMN', '.MONO_INV', '100pF')
    f.r('.MONO_INV', '.MONO_N2', '10k')
    f.r('.MONO_N2', 'MONO_SUM', '10k')
    f.c('.MONO_N2', 'MONO_SUM', '100pF')
    f.opamp((g, '.MONO_SUMN', '.MONO_INV'), (g, '.MONO_N2', 'MONO_SUM'))
    f.switch('MONO_SEL_N', ('MONO_SUM', 'VOL_L', 'OB_L_IN'), ('MONO_SUM', 'VOL_R', 'OB_R_IN'))
    return f.refs


def meters():
    # level meters: a peak detector per channel (op-amp with the diode in its loop, 1uF hold, 330k release)
    # scaled so the output stage's clip level (about 4.2 V peak) is the top led, then an lm3915 in bar mode
    f = Fx('MASTER', 920)
    g, vd = f.g, 'MASTER_+5VD'
    f.s.note('METERS: BUF_x / 3.2 -> peak detector (1uF hold, 330k release, about 0.3 s) -> LM3915 bar, 3 dB '
             'steps, top led at 1.25 V = 4.0 V peak at the output, about 0.5 dB under clipping. led current '
             '12.5 V / 2.4k = 5.2 mA. the LM3915 is pin compatible with the LM3914 symbol used')
    pk = []
    for ch in 'LR':
        p = 'PK_%s_' % ch
        f.r('BUF_%s' % ch, p + 'IN', '33k')
        f.r(p + 'IN', g, '15k')
        f.s.add('Diode:1N4148WS', {'1': p + 'HOLD', '2': p + 'OUT'}, value='1N4148WS', fp='Diode_SMD:D_SOD-323',
                ref=f.ref('D'), by='num')
        f.c(p + 'HOLD', g, '1uF')
        f.r(p + 'HOLD', g, '330k')
        pk.append((p + 'IN', p + 'HOLD', p + 'OUT'))
    f.opamp(*pk)
    for ch in 'LR':
        m = 'MTR_%s_' % ch
        u = f.ref('U')
        leds = {'1': m + '1', '18': m + '2', '17': m + '3', '16': m + '4', '15': m + '5', '14': m + '6',
                '13': m + '7', '12': m + '8', '11': m + '9', '10': m + '10'}
        f.s.add('Driver_LED:LM3914N', dict(leds, **{'2': g, '3': vd, '4': g, '5': 'PK_%s_HOLD' % ch, '6': m + 'REF',
                                                     '7': m + 'REF', '8': g, '9': vd}),
                value='LM3915N-1', fp='Package_DIP:DIP-18_W7.62mm', ref=u, by='num')
        f.decouple(u, vd, val='10uF', fp=C0805)
        f.decouple(u, vd)
        f.r(m + 'REF', g, '2.4k')
        for k in range(1, 11):
            colour = 'RED' if k == 10 else 'YELLOW' if k >= 8 else 'GREEN'
            f.s.add('Device:LED_Small', {'1': m + str(k), '2': vd}, value=colour, fp='LED_SMD:LED_0603_1608Metric',
                    ref=f.ref('D'), by='num')
    return f.refs


def clip():
    # clip: a window comparator per channel on half the output signal, thresholds at about 0.9 dB under the
    # output stage's clip level; its open collector pulls a 220k / 1uF node down, which holds a p-fet and the
    # red led on for about 0.4 s after the last peak
    f = Fx('MASTER', 950)
    g, vd = f.g, 'MASTER_+5VD'
    f.s.note('CLIP: BUF_x / 2 against +/-1.89 V (3.78 V peak at the output, about 0.9 dB under the 4.2 V clip '
             'level of the output stage) -> LM393 window -> 220k / 1uF stretcher (about 0.4 s) -> BSS84 -> red led '
             'at 4.8 mA')
    f.r(f.v5, 'CLIP_TH_P', '15k')
    f.r('CLIP_TH_P', g, '9.1k')
    f.c('CLIP_TH_P', g, '100nF')
    f.r(f.n5, 'CLIP_TH_N', '15k')
    f.r('CLIP_TH_N', g, '9.1k')
    f.c('CLIP_TH_N', g, '100nF')
    for ch in 'LR':
        p = 'CLIP_%s_' % ch
        f.r('BUF_%s' % ch, p + 'IN', '10k')
        f.r(p + 'IN', g, '10k')
        u = f.ref('U')
        f.s.add('Comparator:LM393', {'1': p + 'OC', '2': p + 'IN', '3': 'CLIP_TH_P', '5': p + 'IN', '6': 'CLIP_TH_N',
                                     '7': p + 'OC', '8': f.v5, '4': f.n5}, value='LM393', fp=SOIC8, ref=u, by='num')
        f.decouple(u, f.v5, f.n5)
        f.r(p + 'OC', p + 'HOLD', '470R')
        f.r(vd, p + 'HOLD', '220k')
        f.c(p + 'HOLD', g, '1uF')
        f.s.add('Transistor_FET:BSS84', {'1': p + 'HOLD', '2': vd, '3': p + 'D'}, value='BSS84', fp=SOT23,
                ref=f.ref('Q'), by='num')
        f.r(p + 'D', p + 'A', '620R')
        f.s.add('Device:LED_Small', {'1': g, '2': p + 'A'}, value='RED', fp='LED_SMD:LED_0603_1608Metric',
                ref=f.ref('D'), by='num')
    return f.refs


def mute():
    # output mute: two dpdt relays short the line and headphone outputs to ground until the 12 V has been up for
    # about 2 s. 12V charges 22uF through 120k; once it passes the 9.1 V zener plus a vbe the npn turns on the
    # pnp that feeds the coils. when 12 V falls the diode empties the timing cap into it, so the relays drop at
    # about 9.9 V on the bus, before the analog rails start to sag. MUTE from the panel forces the npn off
    f = Fx('MASTER', 980)
    g, vd = f.g, 'MASTER_+5VD'
    f.s.note('MUTE: K980 (LINE L / R) and K981 (PHONES L / R), G6K-2F-Y 5 V, coils from MASTER_+5VD. released = '
             'outputs shorted to ground and disconnected. on after about 2 s of 12 V (120k / 22uF to 9.1 V zener + '
             'vbe), off at about 9.9 V on the 12 V bus. MUTE_IO is logic from the i2c expander, high = mute, 100k '
             'pull-down')
    f.control('MUTE', sw='MUTE_IO')
    f.r('12V', 'MUTE_T', '120k')
    f.c('MUTE_T', g, '22uF 25V', fp='Capacitor_SMD:C_1210_3225Metric')
    f.s.add('Diode:1N4148WS', {'1': '12V', '2': 'MUTE_T'}, value='1N4148WS', fp='Diode_SMD:D_SOD-323',
            ref=f.ref('D'), by='num')
    f.s.add('Device:D_Zener_Small', {'1': 'MUTE_T', '2': '.MUTE_Z'}, value='BZT52C9V1S', fp='Diode_SMD:D_SOD-323',
            ref=f.ref('D'), by='num')
    f.r('.MUTE_Z', 'MUTE_B', '4.7k')
    f.r('MUTE_B', g, '220k')
    f.bjt('MMBT3904', 'MUTE_B', g, '.MUTE_PB')
    f.r('.MUTE_PB', '.MUTE_QB', '4.7k')
    f.r(vd, '.MUTE_QB', '47k')
    f.bjt('MMBT3906', '.MUTE_QB', vd, 'MUTE_COIL')
    f.s.add('Diode:1N4148WS', {'1': 'MUTE_COIL', '2': g}, value='1N4148WS', fp='Diode_SMD:D_SOD-323',
            ref=f.ref('D'), by='num')
    f.r('MUTE', '.MUTE_OB', '10k')
    f.r('.MUTE_OB', g, '100k')
    f.bjt('MMBT3904', '.MUTE_OB', g, 'MUTE_B')
    # contacts: x1 common (jack side), x2 closed when released (ground), x4 closed when operated (driver)
    for a, z in (('LINE_L', 'LINE_R'), ('HP_L', 'HP_R')):
        f.s.add('Relay:Omron_G6K-2', {'A1': 'MUTE_COIL', 'A2': g, '11': a, '12': g, '14': a + '_DRV',
                                      '21': z, '22': g, '24': z + '_DRV'},
                value='G6K-2F-Y 5VDC', fp='Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y', ref=f.ref('K'), by='num')
    return f.refs


effects.update({'master +5VD': master_supply(), 'mono': mono(), 'meters': meters(), 'clip': clip(),
                'mute': mute()})

# ---- control over the backplane i2c (2026-12-21) ----
# per card a TCA9535 reads the panel switches and drives the circuit enables, and ADS7828s read the pot voltages
# that still go straight from the panel to the circuits. the bus is 3.3 V with its pull-ups on the compute card;
# INT is open drain onto the shared alert line. expander pins are inputs after power-up, so every output has a
# 100k pull-down that gives today's unplugged state: unmuted, stereo, every effect bypassed, filter low pass
# pot taps: 100k from the cv then 82k to ground (x 0.4506, 0..5.55 V full scale on the 2.5 V reference) and 100nF
# at the adc pin. FXA_CV1 (the panel's DRIVE slide, -4..+5 V) gets 56k to +3V3 and 56k to ground instead
# (-5.89..+5.54 V full scale) plus a BAT54S clamp to ground and +3V3. the D1 lines are panel switches, so they
# are read and driven by the expander like the enables


def tca9535(f, v3, addr, ports, alert, sda, scl):
    # addr: (a0, a1, a2) nets. ports: pin name -> net, the rest are left open (set them as outputs, low)
    nets = {'~{INT}': alert, 'A0': addr[0], 'A1': addr[1], 'A2': addr[2], 'SCL': scl, 'SDA': sda, 'VCC': v3,
            'GND': f.g}
    for k in range(16):
        p = 'P%d%d' % (k // 8, k % 8)
        nets[p] = ports.get(p, 'NC')
    a = 0x20 + sum(1 << i for i, n in enumerate(addr) if n == v3)
    u = f.ref('U')
    f.s.add('Interface_Expansion:TCA9535PWR', nets, value='TCA9535PWR 0x%02X' % a, ref=u, by='name')
    f.c(v3, f.g, '100nF')
    return u


def ads7828(f, v3, a0, a1, chans, sda, scl):
    # chans: the adc node of each channel, in channel order
    u = f.ref('U')
    nets = {str(k + 1): chans[k] if k < len(chans) else 'NC' for k in range(8)}
    nets.update({'9': f.g, '10': '.%s_REF' % u, '11': f.g, '12': a0, '13': a1, '14': scl, '15': sda, '16': v3})
    a = 0x48 + (a0 == v3) + 2 * (a1 == v3)
    f.s.add('AUDIO_BOARD:ADS7828', nets, value='ADS7828IPW 0x%02X' % a, fp=TSSOP16, ref=u, by='num')
    f.c(v3, f.g, '100nF')
    f.c('.%s_REF' % u, f.g, '100nF')
    return u


def tap(f, cv, node, v3=None):
    # pot voltage -> adc node without loading the cv (182k, or 128k for the bipolar one)
    f.r(cv, node, '100k')
    if v3:
        f.r(v3, node, '56k')
        f.r(node, f.g, '56k')
        f.s.add('Diode:BAT54S', {'1': f.g, '2': v3, '3': node}, value='BAT54S', fp='Package_TO_SOT_SMD:SOT-23',
                ref=f.ref('D'), by='num')
    else:
        f.r(node, f.g, '82k')
    f.c(node, f.g, '100nF')


def i2c_master():
    f = Fx('MASTER', 1100)
    f.rfp, f.cfp = R0402, C0402
    g, v3 = f.g, '+3V3'
    f.s.note('I2C CONTROL: TCA9535 0x21 on the backplane i2c (J101 a25 SDA, c25 SCL), INT on BP_ALERT_N (c15). '
             'outputs P00 MUTE_IO (high = mute), P01 MONO_IO (high = mono), P02 TREM_EN_IO (high = tremolo in), '
             'P03 FXA_D1_IO (drive mux select), the last two through 74AHCT1G125s to 5 V, 100k pull-downs; inputs '
             'P10 TREM_EN_SW, P11 FXA_D1_SW (panel switches on J119 pins 10 and 6). ADS7828 0x48 reads FXA_CV1 '
             '(CH0, -5.89..+5.54 V), TREM_RATE, TREM_DEPTH (CH1-2, 0..5.55 V)')
    tca9535(f, v3, (v3, g, g), {'P00': 'MUTE_IO', 'P01': 'MONO_IO', 'P02': 'TREM_EN_IO', 'P03': 'FXA_D1_IO',
                                'P10': 'TREM_EN_SW', 'P11': 'FXA_D1_SW'},
            'MASTER_BP_ALERT_N', 'MASTER_BP_SDA', 'MASTER_BP_SCL')
    for io, drv in (('TREM_EN_IO', 'TREM_EN_DRV'), ('FXA_D1_IO', 'FXA_D1')):
        f.r(io, g, '100k')
        u = f.ref('U')
        f.s.add('74xGxx:74AHCT1G125', {'1': g, '2': io, '3': g, '4': drv, '5': f.v5},
                value='74AHCT1G125', fp=SOT235, ref=u, by='num')
        f.c(f.v5, g, '100nF')
    # the D1 switch had no pull on the card: open now reads low
    f.r('FXA_D1_SW', g, '100k')
    ch = ['.M_AIN%d' % k for k in range(3)]
    ads7828(f, v3, g, g, ch, 'MASTER_BP_SDA', 'MASTER_BP_SCL')
    # FXA_CV1 sets an lm13700 bias current and means something from about -3.8 V up, so it is read bipolar
    tap(f, 'FXA_CV1', ch[0], v3)
    for cv, node in zip(('TREM_RATE_FFC', 'TREM_DEPTH_FFC'), ch[1:]):
        tap(f, cv, node)
    return f.refs


def i2c_fx():
    f = Fx('FX', 1200)
    f.rfp, f.cfp = R0402, C0402
    g, v3, va = f.g, 'FX_+3V3', 'FX_+3V3_ADC'
    # (expander output -> 5 V buffer -> circuit net, panel switch net) on P0n / P1n
    lines = [('DLY_EN', 'DLY_EN_DRV'), ('REV_EN', 'REV_EN_DRV'), ('FXB_EN3', 'FXB_EN3'), ('MODE_A', 'MODE_A'),
             ('MODE_B', 'MODE_B'), ('VCF_MODE_SEL', 'VCF_MODE_SEL'), ('FXB_D1', 'FXB_D1')]
    f.s.note('I2C CONTROL: TCA9535 0x22 on the backplane i2c (J102 a25 SDA, c25 SCL), INT on BP_ALERT_N (c15). '
             'outputs P00-P06 (DLY_EN, REV_EN, FXB_EN3, MODE_A, MODE_B, VCF_MODE_SEL, FXB_D1, high = on) go through '
             'a 74AHCT541 to 5 V logic, 100k pull-downs at its inputs; inputs P10-P16 read the same panel switches '
             '(_SW). ADS7828 0x49 reads the J125 cvs, 0x4A the J126 cvs, 0..5.55 V')
    # one regulator for the expander side, one beside the adcs, both from the backplane +5V
    for out in (v3, va):
        u = f.ref('U')
        f.s.add('Regulator_Linear:AP2112K-3.3', {'1': 'FX_+5VD', '2': g, '3': 'FX_+5VD', '5': out},
                value='AP2112K-3.3', fp=SOT235, ref=u, by='num')
        f.c('FX_+5VD', g, '1uF')
        f.c(out, g, '1uF')
    ports = {}
    for k, (name, drv) in enumerate(lines):
        ports['P0%d' % k] = name + '_IO'
        ports['P1%d' % k] = name + '_SW'
    tca9535(f, v3, (g, v3, g), ports, 'FX_BP_ALERT_N', 'FX_BP_SDA', 'FX_BP_SCL')
    u = f.ref('U')
    # channels taken in reverse (P00 on A6 / Y6 ... P06 on A0 / Y0): with the buffer turned 180 degrees beside the
    # expander its inputs line up with P00-P06 in the same order
    nets = {'1': g, '19': g, '10': g, '20': f.v5, '9': g, '11': 'NC'}
    for k, (name, drv) in enumerate(lines):
        nets[str(8 - k)] = name + '_IO'
        nets[str(12 + k)] = drv
    f.s.add('74xx:74AHCT541', nets, value='74AHCT541', fp=TSSOP20, ref=u, by='num')
    f.c(f.v5, g, '100nF')
    for name, drv in lines:
        f.r(name + '_IO', g, '100k')
    # the switches without a pull-down of their own (DLY_EN and REV_EN keep R303 and R401)
    for name in ('FXB_EN3', 'MODE_A', 'MODE_B', 'VCF_MODE_SEL', 'FXB_D1'):
        f.r(name + '_SW', g, '100k')
    for a0, a1, cvs, p in ((va, g, ['MF_CV_CUTOFF', 'VCF_CV_CUTOFF', 'MF_CV_RES', 'CV_VCA', 'CV_MOD'], 'FA'),
                           (g, va, ['FXB_CV1', 'DLY_TIME_FFC', 'DLY_FB_FFC', 'DLY_MIX_FFC', 'REV_MIX_FFC'],
                            'FB')):
        ch = ['.%s_AIN%d' % (p, k) for k in range(len(cvs))]
        ads7828(f, va, a0, a1, ch, 'FX_BP_SDA', 'FX_BP_SCL')
        for cv, node in zip(cvs, ch):
            tap(f, cv, node)
    return f.refs


effects.update({'i2c master': i2c_master(), 'i2c fx': i2c_fx()})

# no net may span two cards
span = collections.defaultdict(set)
for (r, p), net in d.expect.items():
    span[(card_of[r], net) if net.startswith('.') else net].add(card_of[r])
shared = {k: v for k, v in span.items() if len(v) > 1}
assert not shared, shared

sch.write(d, OUT)
# sch.py stamps the compute board's title block
for fn in glob.glob(os.path.join(OUT, '*.kicad_sch')):
    t = open(fn).read()
    t = t.replace('(rev "v1_r1")', '(rev "v2_r1")')
    t = t.replace('STM32H755BIT6 + XC7A100T-2FGG484 main compute board', 'audio cards: master, filter, drive, chorus')
    open(fn, 'w').write(t)

sf = os.path.join(OUT, PROJECT + '.kicad_sch')
subprocess.run(['kicad-cli', 'sch', 'erc', '--severity-all', '-o', os.path.join(OUT, 'erc.rpt'), sf], check=False, capture_output=True)
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '-o', os.path.join(OUT, 'out.net'), sf], check=True, capture_output=True)
nets, comps = netlist(os.path.join(OUT, 'out.net'))
where = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
bad = [(k, n, where.get(k)) for k, n in d.expect.items()
       if where.get(k) is None or where[k].split('/')[-1] != n.lstrip('.').split('/')[-1]]
# same grouping both ways: no expected net split or joined with another, no net across cards
want = collections.Counter((card_of[r], n) for (r, p), n in d.expect.items())
for name, nodes in nets.items():
    cards = {card_of.get(r) for r, p in nodes}
    exp = {d.expect.get(k) for k in nodes}
    if exp == {None} and len(nodes) == 1 and name.startswith('unconnected-'):
        continue
    if len(cards) != 1 or len(exp) != 1 or want[(cards.pop(), exp.pop())] != len(nodes):
        bad.append((name, sorted(exp, key=str), len(nodes)))
print('components: %d, nets: %d, expected pins: %d, mismatches: %d %s' % (len(comps), len(nets), len(d.expect), len(bad), bad[:5]))
print('v1 parts: %d kept, %d dropped' % (len(pins), len(dropped)))
for why in list(DELETE) + ['v1 power sheet']:
    print('  dropped (%s): %s' % (why, ' '.join(sorted((r for r in dropped if dropped[r] == why), key=natural))))
for card in CARDS:
    refs = [r for r in comps if card_of[r] == card]
    single = sorted(n for (c, n), k in want.items() if c == card and k == 1)
    print('%s: %d parts, added %s' % (card, len(refs), ' '.join(added[card])))
    print('  single-node nets: %s' % ' '.join(single))
assert not [n for (c, n), k in want.items() if c == 'FX' and k == 1], 'single-node net'
for name, refs in effects.items():
    kinds = collections.Counter(re.sub(r'\d', '', r) for r in refs)
    print('%s: %d parts %s' % (name, len(refs), dict(kinds)))
print('decoupling added: %s' % ', '.join(decoupled))
print('units not placed in v1 (pins stay open): %s' % unplaced)
erc = collections.Counter(re.findall(r'^\[(\w+)\]', open(os.path.join(OUT, 'erc.rpt')).read(), re.M))
sev = collections.Counter(re.findall(r'; (error|warning)', open(os.path.join(OUT, 'erc.rpt')).read()))
print('erc: %s %s' % (dict(sev), dict(erc)))
