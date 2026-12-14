import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
import sch  # noqa: E402
from dcommon import C, R, LED, FB  # noqa: E402
from sx import netlist  # noqa: E402

# backplane schematic generator (same library as the compute board). passive bus of identical slots plus
# power entry, per-slot current monitors and bus termination. usage: build.py <out dir>
OUT = sys.argv[1]
PROJECT = 'BACKPLANE'
SLOTS = 6
RAILS = ['+12V_IN', '+12V', '+5V', '+3V3'] + ['S%d_12V' % i for i in range(SLOTS)]
DIN_F = 'Connector_DIN:DIN41612_C_3x32_Female_Vertical_THT'
# the slot pinout, shared with every card (see MAIN_COMPUTE_BOARD docs/backplane.md)
BUS = {'c5': 'BP_CANH', 'c6': 'BP_CANL', 'a15': 'BP_RESET_N', 'c15': 'BP_ALERT_N', 'a17': 'BP_SYNC_CLK',
       'c17': 'BP_SYNC', 'a19': 'BP_LINK0', 'c19': 'BP_LINK1', 'a21': 'BP_LINK2', 'a23': 'BP_RS485_A',
       'c23': 'BP_RS485_B', 'a25': 'BP_SDA', 'c25': 'BP_SCL', 'a30': '+5V',
       'c30': '+5V'}
# ethernet pairs: slot 0 only, straight to the two jacks (not bussed)
ETH = {'A': {'a7': 'ETHA_TXP', 'c7': 'ETHA_TXN', 'a9': 'ETHA_RXP', 'c9': 'ETHA_RXN'},
       'B': {'a11': 'ETHB_TXP', 'c11': 'ETHB_TXN', 'a13': 'ETHB_RXP', 'c13': 'ETHB_RXN'}}
ADDR = ['a27', 'c27', 'a29']          # slot address bits 0..2: tied to gnd for 0, left open for 1
INA_ADDR = [('GND', 'GND', '0x40'), ('GND', '+3V3', '0x41'), ('GND', 'BP_SDA', '0x42'), ('GND', 'BP_SCL', '0x43'),
            ('+3V3', 'GND', '0x44'), ('+3V3', '+3V3', '0x45')]     # (A1, A0, address)

d = sch.Design(PROJECT, RAILS)
pro = os.path.join(OUT, PROJECT + '.kicad_pro')
try:
    d.root_uuid = json.load(open(pro))['schematic']['top_level_sheets'][0]['uuid']
except (OSError, KeyError, IndexError):
    pass

s = d.sheet('POWER', 'power entry, +5V, +3V3, bus termination', width=420)
s.note('bus voltage in on the barrel jack or the banana sockets (one source). the parts here take 9 to 24 V; with the compute card fitted the bus must be 12 V. +5V and +3V3 are made here. no -12 V: a card that needs it makes its own')
s.add('Connector:Barrel_Jack_Switch', {'1': '.VIN_RAW', '2': 'GND', '3': 'GND'}, value='12V IN 5.5x2.1',
      fp='Connector_BarrelJack:BarrelJack_Horizontal', prefix='J')
# bench supply: 4 mm banana sockets for the bus voltage and ground
for n, lab in (('.VIN_RAW', 'VIN +'), ('GND', 'GND')):
    s.add('Connector_Generic:Conn_01x01', {'1': n}, value=lab, fp='Connector:Banana_Jack_1Pin', prefix='J')
s.add('Device:Fuse', {'1': '.VIN_RAW', '2': '+12V'}, value='5A', fp='Fuse:Fuse_1812_4532Metric', prefix='F')
s.add('Device:C_Polarized', {'1': '+12V', '2': 'GND'}, value='470uF 35V', fp='Capacitor_THT:CP_Radial_D10.0mm_P5.00mm', prefix='C')
C(s, '+12V', 'GND', '100nF', fp='Capacitor_SMD:C_0603_1608Metric')
# +5V: drop-in switching module with the 7805 pinout
s.add('Regulator_Linear:L7805', {'1': '+12V', '2': 'GND', '3': '+5V'}, value='R-78E5.0-0.5',
      fp='Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT', prefix='U')
C(s, '+12V', 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
C(s, '+5V', 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
# +3V3 for the monitors only
s.add('Regulator_Linear:AP2112K-3.3', {'VIN': '+5V', 'EN': '+5V', 'GND': 'GND', 'VOUT': '+3V3', 'NC': 'NC'},
      value='AP2112K-3.3', fp='Package_TO_SOT_SMD:SOT-23-5', prefix='U')
C(s, '+5V', 'GND', '1uF', fp='Capacitor_SMD:C_0603_1608Metric')
C(s, '+3V3', 'GND', '1uF', fp='Capacitor_SMD:C_0603_1608Metric')
for rail, col in (('+12V', 'GREEN'), ('+5V', 'GREEN'), ('+3V3', 'GREEN')):
    a = '.LED_' + rail.strip('+')
    R(s, rail, a, {'+12V': '4.7k', '+5V': '1.5k', '+3V3': '1k'}[rail], fp='Resistor_SMD:R_0603_1608Metric')
    LED(s, 'GND', a, col)
# plated m3 holes at the four corners, grounded
for _ in range(4):
    s.add('Mechanical:MountingHole_Pad', {'1': 'GND'}, value='M3', fp='MountingHole:MountingHole_3.2mm_M3_Pad_Via', prefix='H')
# termination at both ends of each differential bus, each behind a solder jumper
for bus, (p, n) in (('CAN', ('BP_CANH', 'BP_CANL')), ('RS485', ('BP_RS485_A', 'BP_RS485_B'))):
    for end in ('A', 'B'):
        t = '.%s_TERM_%s' % (bus, end)
        s.add('Jumper:SolderJumper_2_Open', {'A': p, 'B': t}, value='%s TERM %s' % (bus, end),
              fp='Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', prefix='JP')
        R(s, t, n, '120', fp='Resistor_SMD:R_0603_1608Metric')
# rs-485 idle bias: 390R each side gives about 230 mV across the two 120R terminations (1k gave under 100 mV)
R(s, '+3V3', 'BP_RS485_A', '390', fp='Resistor_SMD:R_0603_1608Metric')
R(s, 'BP_RS485_B', 'GND', '390', fp='Resistor_SMD:R_0603_1608Metric')

for i in range(SLOTS):
    s = d.sheet('SLOT%d' % i, 'slot %d%s' % (i, ' (compute / master)' if i == 0 else ''), width=420)
    bp = {}
    for r in 'abc':
        for k in range(1, 33):
            bp['%s%d' % (r, k)] = 'NC'
        for k in (1, 2):
            bp['%s%d' % (r, k)] = 'S%d_12V' % i
        for k in (3, 32):
            bp['%s%d' % (r, k)] = 'GND'
    for k in range(4, 32, 2):
        bp['b%d' % k] = 'GND'
    bp.update(BUS)
    if i == 0:
        for m in ETH.values():
            bp.update(m)
    for bit, pin in enumerate(ADDR):
        if not (i >> bit) & 1:
            bp[pin] = 'GND'
    s.add('Connector:DIN41612_03x32_C_Split', bp, value='SLOT%d' % i, fp=DIN_F, prefix='J')
    # +12V to the slot through a shunt, measured by an ina226 on the shared i2c bus
    s.add('Device:R', {'1': '+12V', '2': 'S%d_12V' % i}, value='10m 1%', fp='Resistor_SMD:R_2512_6332Metric', prefix='R')
    a1, a0, addr = INA_ADDR[i]
    s.add('Sensor_Energy:INA226', {'Vin+': '+12V', 'Vin-': 'S%d_12V' % i, 'Vbus': 'S%d_12V' % i, 'VS': '+3V3',
                                   'GND': 'GND', 'SDA': 'BP_SDA', 'SCL': 'BP_SCL', '~{Alert}': 'BP_ALERT_N',
                                   'A1': a1, 'A0': a0}, value='INA226 %s' % addr,
          fp='Package_SO:MSOP-10_3x3mm_P0.5mm', prefix='U')
    C(s, '+3V3', 'GND', '100nF', fp='Capacitor_SMD:C_0603_1608Metric')
    C(s, 'S%d_12V' % i, 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')

# after the slots so the existing references keep their numbers
s = d.sheet('ETH', 'ethernet jacks for slot 0', width=420)
s.note('two 10/100 ports with the magnetics in the jack, wired only to slot 0. A = STM32 port, B = FPGA port. centre taps go to +3V3 through a bead, 100 nF at the jack. jack leds not used')
for port, who in (('A', 'MCU'), ('B', 'FPGA')):
    n, ct = 'ETH' + port, '.ETH%s_CT' % port
    s.add('Connector:RJ45_Hanrun_HR911105A_Horizontal',
          {'1': n + '_TXP', '2': n + '_TXN', '3': n + '_RXP', '6': n + '_RXN', '4': ct, '5': ct,
           '8': 'GND', '9': 'NC', '10': 'NC', '11': 'NC', '12': 'NC', 'SH': 'GND'},
          value='HR911105A', fp='Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal', prefix='J',
          props={'Port': 'ETH %s (%s)' % (port, who)})
    FB(s, ct, '+3V3', fp='Inductor_SMD:L_0805_2012Metric')
    C(s, ct, 'GND', '100nF', fp='Capacitor_SMD:C_0603_1608Metric')

sch.write(d, OUT)
sf = os.path.join(OUT, PROJECT + '.kicad_sch')
subprocess.run(['kicad-cli', 'sch', 'erc', '--severity-all', '-o', os.path.join(OUT, 'erc.rpt'), sf], check=False, capture_output=True)
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '-o', os.path.join(OUT, 'out.net'), sf], check=True, capture_output=True)
nets, comps = netlist(os.path.join(OUT, 'out.net'))
where = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
bad = [(k, n, where.get(k)) for k, n in d.expect.items() if where.get(k) is None or (not n.startswith('.') and where.get(k).split('/')[-1] != n.split('/')[-1])]
print('components: %d, nets: %d, expected pins: %d, mismatches: %d %s' % (len(comps), len(nets), len(d.expect), len(bad), bad[:5]))
