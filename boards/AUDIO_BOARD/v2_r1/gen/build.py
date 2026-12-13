import collections
import glob
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
import sch  # noqa: E402
from dcommon import C, FB, LED, R  # noqa: E402
from sx import Q, dump, find, first, netlist, parse  # noqa: E402

# audio board v2 schematic generator: the v1 circuit (read from v1_netlist.xml) split over four cards,
# plus the v2 changes below. usage: build.py <out dir>
OUT = sys.argv[1]
PROJECT = 'AUDIO_BOARD'
CARDS = ['MASTER', 'FILTER', 'DRIVE', 'CHORUS']
PFX = {'MASTER': '', 'FILTER': 'FILT_', 'DRIVE': 'FXA_', 'CHORUS': 'FXB_'}
SHEET_CARD = {'/': 'MASTER', '/FRONTEND/': 'MASTER', '/OUTPUT_BUF/': 'MASTER', '/POWER/': 'MASTER',
              '/MASTER_FILTER/': 'FILTER', '/ANALOG_FILTER_CV/': 'FILTER',
              '/FX_CHAIN/': 'DRIVE', '/FX_CONTROL/': 'DRIVE', '/FX_CHORUS/': 'CHORUS'}
# C55 decouples +3V3, which only exists on the master
CARD_OF = {'C55': 'MASTER'}
DIN_REF = {'DRIVE': 'J101', 'FILTER': 'J102', 'MASTER': 'J103', 'CHORUS': 'J104'}
UFL_REF = {'DRIVE': 111, 'FILTER': 121, 'MASTER': 131, 'CHORUS': 141}
DIN_FP = 'Connector_DIN:DIN41612_C_3x32_Male_Horizontal_THT'
UFL_FP = 'Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical'
FFC_FP = 'Connector_FFC-FPC:Hirose_FH12-10S-0.5SH_1x10-1MP_P0.50mm_Horizontal'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1206 = 'Capacitor_SMD:C_1206_3216Metric'
R0603 = 'Resistor_SMD:R_0603_1608Metric'
FB0805 = 'Inductor_SMD:L_0805_2012Metric'

# v1 parts that are not carried over
POWER_KEEP = {'U22', 'C56', 'C57', 'D3', 'R13'}        # +3V3 for J8 stays on the master
DELETE = {
    'v1 M2 holes': ['H1', 'H2', 'H3', 'H4'],
    'audio links replaced by the per-card U.FL': ['J2', 'J3', 'J13', 'J14', 'J15', 'J16'],
    'inter-cell audio links': ['J9', 'J10', 'J11', 'J12', 'J18', 'J19', 'J20', 'J21'],
    'master to filter cv ffc': ['J22', 'J17'],
    'spi dacs with their vref and bulk caps': ['U7', 'C25', 'C54', 'U20', 'C50', 'C52', 'C53'],
}

# explicit net changes, (card, v1 net) -> v2 net. two v1 nets with one v2 name are a merge
RENAME = {
    # master audio input now arrives on J131 / J132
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
    ('CHORUS', '/FX_CHORUS/GND'): 'FXB_GND',
    ('CHORUS', '/FX_CHORUS/VGGB'): 'FXB_VGG',
    ('CHORUS', '/FX_CHORUS/FX_EN3'): 'FXB_EN3',
}

# audio U.FL per card: in l, in r, out l, out r
UFL = {'MASTER': ['IN_L', 'IN_R', 'LINE_L', 'LINE_R'],
       'FILTER': ['FILT_L_IN', 'FILT_R_IN', 'AUDIO_L_OUT', 'AUDIO_R_OUT'],
       'DRIVE': ['FXA_L_IN', 'FXA_R_IN', 'FXA_L_OUT', 'FXA_R_OUT'],
       'CHORUS': ['FXB_L_IN', 'FXB_R_IN', 'FXB_L_OUT', 'FXB_R_OUT']}
# control ffc per card, pins 1..10. V5 / N5 / G are the card's rails
# the filter has 8 control nets: its pots only need +5V and one ground
CTRL = {'FILTER': ['V5', 'G', 'MF_CV_CUTOFF', 'VCF_CV_CUTOFF', 'MF_CV_RES', 'CV_VCA', 'CV_MOD', 'MODE_A', 'MODE_B',
                   'VCF_MODE_SEL'],
        'DRIVE': ['V5', 'N5', 'G', 'FXA_CV1', 'G', 'FXA_D1', 'G', 'NC', 'NC', 'G'],
        'CHORUS': ['V5', 'N5', 'G', 'FXB_CV1', 'G', 'FXB_D1', 'G', 'FXB_EN3', 'NC', 'G']}
NOTES = {
    'MASTER': 'master out: U.FL in -> input filter / buffer -> output buffer -> jacks. J7 / J8 pass spi to the panel',
    'FILTER': 'filter: U.FL in -> vcf / vca (LM13700) -> state variable filter -> U.FL out. control voltages from the panel on J125',
    'DRIVE': 'fx drive: U.FL in -> drive / tremolo -> U.FL out. control voltages from the panel on J115',
    'CHORUS': 'fx chorus: U.FL in -> bbd chorus (MN3207 on +5V) -> U.FL out. control voltages from the panel on J145',
}


def natural(ref):
    m = re.match(r'([A-Za-z#]+)(\d+)', ref)
    return (m.group(1), int(m.group(2)))


def rails(card):
    p = PFX[card]
    return {'G': p + 'GND', 'V5': p + '+5V', 'N5': p + '-5V', 'V12': p + '12V',
            'VIN': p + '12V_IN', 'RAW': p + '-5V_RAW'}


def supply_of(net):
    # which supply a v1 net is, whichever cell it was on
    for k in ('GND', '+5V', '-5V'):
        if net in [p + k for p in PFX.values()]:
            return k
    return None


def v2net(card, net):
    k = supply_of(net)
    if k:
        return PFX[card] + k
    if (card, net) in RENAME:
        return RENAME[(card, net)]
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
card_of = {r: CARD_OF.get(r, SHEET_CARD[c['sheet']]) for r, c in v1.items() if r not in dropped}

# v2 pin maps, and a guard against two v1 nets sharing a v2 name by accident
pins = {}
origin = collections.defaultdict(set)
for r, card in card_of.items():
    pins[r] = {}
    for p, net in v1[r]['pins'].items():
        new = v2net(card, net)
        pins[r][p] = new
        if new != 'NC' and not supply_of(net) and (card, net) not in RENAME:
            origin[(card, new)].add(net)
clash = {k: v for k, v in origin.items() if len(v) > 1}
assert not clash, clash
signals = {card: {n for r, c in card_of.items() if c == card for n in pins[r].values()} for card in CARDS}

# the 1/4 inch jack symbol is project-local: take it from a library next to the output, else from v1
libpath = os.path.join(OUT, PROJECT + '.kicad_sym')
if not os.path.exists(libpath):
    src = os.path.join(HERE, '..', PROJECT + '.kicad_sym')
    if os.path.exists(src):
        open(libpath, 'w').write(open(src).read())
    else:
        old = parse(open(os.path.join(HERE, '..', PROJECT + '.kicad_sch')).read())
        sym = [s for s in find(first(old, 'lib_symbols'), 'symbol') if s[1] == 'ACJS-MHOM:ACJS-MHOM'][0]
        sym[1] = Q('ACJS-MHOM')
        lib = ['kicad_symbol_lib', ['version', 20251024], ['generator', Q('kicad_symbol_editor')],
               ['generator_version', Q('10.0')], sym]
        open(libpath, 'w').write(dump(lib) + '\n')
sch.LIBS['ACJS-MHOM'] = libpath
open(os.path.join(OUT, 'sym-lib-table'), 'w').write(
    '(sym_lib_table\n\t(version 7)\n\t(lib (name "ACJS-MHOM") (type "KiCad") (uri "${KIPRJMOD}/%s.kicad_sym") '
    '(options "") (descr "audio board custom symbols"))\n)\n' % PROJECT)

RAILS = ['+3V3'] + [rails(c)[k] for c in CARDS for k in ('G', 'V5', 'N5', 'V12') if rails(c)[k] != 'GND']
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
decoupled = []
ANALOG = ('OPA1678', 'LM13700', '4052', '4053', 'MN3207', 'MN3101')


def supply(s, card):
    # +12V from the backplane -> ferrite -> 5 V regulator -> charge pump for -5V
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
    s.add('Connector:DIN41612_03x32_C_Split', bp, value='BACKPLANE', fp=DIN_FP, ref=DIN_REF[card])
    FB(s, n['VIN'], n['V12'], fp=FB0805)
    C(s, n['V12'], g, '10uF 25V', fp=C1206)
    C(s, n['V12'], g, '100nF 50V', fp=C0603)
    s.add('Regulator_Linear:L7805', {'1': n['V12'], '2': g, '3': v5}, value='L78M05CDT',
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
    for i, k in enumerate(('G', 'V12', 'N5')):
        s.pwr_flag(n[k], 330.2 + 12.7 * i, 12.7)


for card in CARDS:
    n = rails(card)
    s = d.sheet(card, card.lower() + ' card', width=420)
    s.note(NOTES[card])
    s.note('rails: %s -> ferrite -> L78M05 -> %s -> LTC660 -> ferrite -> %s. this card shares no net with the others'
           % (n['VIN'], n['V5'], n['N5']))
    before = set(d.used_refs)
    supply(s, card)
    for i, (lab, net) in enumerate(zip(('IN L', 'IN R', 'OUT L', 'OUT R'), UFL[card])):
        assert net in signals[card], net
        s.add('Connector:Conn_Coaxial_Small', {'1': net, '2': n['G']}, value=lab, fp=UFL_FP,
              ref='J%d' % (UFL_REF[card] + i))
    if card in CTRL:
        ctl = [n.get(x, x) for x in CTRL[card]]
        assert all(x in signals[card] for x in ctl if x != 'NC'), ctl
        s.add('Connector_Generic:Conn_01x10', {str(i + 1): x for i, x in enumerate(ctl)},
              value=card + ' CTRL', fp=FFC_FP, ref='J%d' % (UFL_REF[card] + 4))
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
print('decoupling added: %s' % ', '.join(decoupled))
print('units not placed in v1 (pins stay open): %s' % unplaced)
erc = collections.Counter(re.findall(r'^\[(\w+)\]', open(os.path.join(OUT, 'erc.rpt')).read(), re.M))
sev = collections.Counter(re.findall(r'; (error|warning)', open(os.path.join(OUT, 'erc.rpt')).read()))
print('erc: %s %s' % (dict(sev), dict(erc)))
