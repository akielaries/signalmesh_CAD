import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
import sch  # noqa: E402
from dcommon import C, R, LED, FB  # noqa: E402
import mklib  # noqa: E402
from sx import Q, dump, netlist  # noqa: E402

# backplane schematic generator (same library as the compute board). bus of identical slots plus power
# entry, per-slot current monitors, bus termination and an 8-port ethernet switch. usage: build.py <out dir>
OUT = sys.argv[1]
PROJECT = 'BACKPLANE'
SLOTS = 6
RAILS = ['+12V_IN', 'VBUS', '+5V', '+3V3', '+3V3_SW'] + ['S%d_VBUS' % i for i in range(SLOTS)]
DIN_F = 'Connector_DIN:DIN41612_C_3x32_Female_Vertical_THT'
# the slot pinout, shared with every card (see MAIN_COMPUTE_BOARD docs/backplane.md)
BUS = {'c5': 'BP_CANH', 'c6': 'BP_CANL', 'a15': 'BP_RESET_N', 'c15': 'BP_ALERT_N',
       'c17': 'BP_SYNC', 'a19': 'BP_LINK0', 'c19': 'BP_LINK1', 'a21': 'BP_LINK2', 'a23': 'BP_RS485_A',
       'c23': 'BP_RS485_B', 'a25': 'BP_SDA', 'c25': 'BP_SCL', 'a30': '+5V',
       'c30': '+5V'}
# second set of bus groups (docs/slot.md): same pin on every slot, routed on In2 by gen/wirebus.py
BUS.update({'a4': 'BP_TDM_BCLK', 'c4': 'BP_TDM_FS', 'a8': 'BP_TDM_D0', 'c8': 'BP_TDM_D1',
            'a10': 'BP_LINK3', 'c10': 'BP_LINK4', 'a12': 'BP_LINK5', 'c12': 'BP_LINK6', 'c21': 'BP_LINK7',
            'a18': 'BP_TRIG0', 'c18': 'BP_TRIG1', 'a20': 'BP_TRIG2', 'c20': 'BP_TRIG3',
            'a22': 'BP_AUX_UART_TX', 'c22': 'BP_AUX_UART_RX',
            'a24': 'BP_SPI_SCK', 'c24': 'BP_SPI_MOSI', 'a26': 'BP_SPI_MISO',
            'a28': 'BP_VNEG', 'c28': 'BP_VNEG', 'a31': 'BP_3V3_AUX', 'c31': 'BP_3V3_AUX',
            'b9': 'BP_JTAG_TCK', 'b11': 'BP_JTAG_TMS'})
# chains: out of slot n into slot n + 1. daisy line b7 -> b5 (open at both ends of the backplane);
# jtag data b15 (tdo) -> b13 (tdi), with slot 5 returned to slot 0 so a card in slot 0 can run the chain
CHAIN = {'daisy': ('b5', 'b7'), 'jtag': ('b13', 'b15')}
# a17 is not bussed: every slot gets its own copy of the 24.576 MHz sync clock from the fan-out buffer
SYNC_CLK = 'a17'
# one line per slot to the i2c expander on the backplane
SPI_CS, PRESENT = 'c26', 'c29'
EXP_ADDR = '0x26'
# ethernet: every slot has one 10/100 port on a7/c7 (card tx) and a9/c9 (card rx); slot 0 has a second one
# on a11/c11, a13/c13. all go to the switch, never slot to slot. names are from the card's point of view
ETH_PINS = (('a7', 'TXP'), ('c7', 'TXN'), ('a9', 'RXP'), ('c9', 'RXN'))
ETH2_PINS = (('a11', 'TXP'), ('c11', 'TXN'), ('a13', 'RXP'), ('c13', 'RXN'))
# switch port (as labelled on the board) -> connector side net prefix; port 1 is the uplink jack
SW_PORT = {2: 'S0_ETH', 3: 'S0_ETH2', 4: 'S1_ETH', 5: 'S2_ETH', 6: 'S3_ETH', 7: 'S4_ETH', 8: 'S5_ETH'}
# IP178G pins per chip port: TXOP, TXOM, RXIP, RXIM, LINK_LED (datasheet IP178G-DS-R05, pin diagram and
# tables 3.2 / 3.8). board port n is chip port 8 - n, so ports run in order round the package
SW_MDI = {0: (59, 60, 57, 58, 50), 1: (63, 62, 65, 64, 49), 2: (1, 2, 67, 68, 48), 3: (5, 4, 7, 6, 47),
          4: (14, 15, 12, 13, 46), 5: (18, 17, 20, 19, 44), 6: (25, 26, 23, 24, 43), 7: (29, 28, 31, 30, 42)}
ADDR = ['a27', 'c27', 'a29']          # slot address bits 0..2: tied to gnd for 0, left open for 1
INA_ADDR = [('GND', 'GND', '0x40'), ('GND', '+3V3', '0x41'), ('GND', 'BP_SDA', '0x42'), ('GND', 'BP_SCL', '0x43'),
            ('+3V3', 'GND', '0x44'), ('+3V3', '+3V3', '0x45')]     # (A1, A0, address)

d = sch.Design(PROJECT, RAILS)
pro = os.path.join(OUT, PROJECT + '.kicad_pro')
try:
    d.root_uuid = json.load(open(pro))['schematic']['top_level_sheets'][0]['uuid']
except (OSError, KeyError, IndexError):
    pass
# kicad may save a nil root uuid in the project: keep the one of the root schematic already in the out dir
try:
    d.root_uuid = re.search(r'\(uuid "([0-9a-f-]+)"\)', open(os.path.join(OUT, PROJECT + '.kicad_sch')).read()).group(1)
except (OSError, AttributeError):
    pass

s = d.sheet('POWER', 'power entry, +5V, +3V3, bus termination', width=420)
s.note('bus voltage in on the barrel jack or the banana sockets (one source). the parts here take 9 to 24 V; with the compute card fitted the bus must be 12 V. +5V and +3V3 are made here. no -12 V: a card that needs it makes its own')
s.add('Connector:Barrel_Jack_Switch', {'1': '.VIN_RAW', '2': 'GND', '3': 'GND'}, value='VIN 5.5x2.1',
      fp='Connector_BarrelJack:BarrelJack_Horizontal', prefix='J')
# bench supply: 4 mm banana sockets for the bus voltage and ground
for n, lab in (('.VIN_RAW', 'VIN +'), ('GND', 'GND')):
    s.add('Connector_Generic:Conn_01x01', {'1': n}, value=lab, fp='Connector:Banana_Jack_1Pin', prefix='J')
s.add('Device:Fuse', {'1': '.VIN_RAW', '2': 'VBUS'}, value='5A', fp='Fuse:Fuse_1812_4532Metric', prefix='F')
s.add('Device:C_Polarized', {'1': 'VBUS', '2': 'GND'}, value='470uF 35V', fp='Capacitor_THT:CP_Radial_D10.0mm_P5.00mm', prefix='C')
C(s, 'VBUS', 'GND', '100nF', fp='Capacitor_SMD:C_0603_1608Metric')
# +5V: drop-in switching module with the 7805 pinout
s.add('Regulator_Linear:L7805', {'1': 'VBUS', '2': 'GND', '3': '+5V'}, value='R-78E5.0-0.5',
      fp='Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT', prefix='U')
C(s, 'VBUS', 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
C(s, '+5V', 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
# +3V3 for the monitors only
s.add('Regulator_Linear:AP2112K-3.3', {'VIN': '+5V', 'EN': '+5V', 'GND': 'GND', 'VOUT': '+3V3', 'NC': 'NC'},
      value='AP2112K-3.3', fp='Package_TO_SOT_SMD:SOT-23-5', prefix='U')
C(s, '+5V', 'GND', '1uF', fp='Capacitor_SMD:C_0603_1608Metric')
C(s, '+3V3', 'GND', '1uF', fp='Capacitor_SMD:C_0603_1608Metric')
for rail, col in (('VBUS', 'GREEN'), ('+5V', 'GREEN'), ('+3V3', 'GREEN')):
    a = '.LED_' + rail.strip('+')
    R(s, rail, a, {'VBUS': '4.7k', '+5V': '1.5k', '+3V3': '1k'}[rail], fp='Resistor_SMD:R_0603_1608Metric')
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
            bp['%s%d' % (r, k)] = 'S%d_VBUS' % i
        for k in (3, 32):
            bp['%s%d' % (r, k)] = 'GND'
    for k in range(4, 32, 2):
        bp['b%d' % k] = 'GND'
    bp.update(BUS)
    bp[SYNC_CLK] = 'BP_SYNC_CLK_S%d' % i
    if i < SLOTS - 1:
        bp[CHAIN['daisy'][1]] = 'BP_DAISY_%d' % i
    if i > 0:
        bp[CHAIN['daisy'][0]] = 'BP_DAISY_%d' % (i - 1)
    bp[CHAIN['jtag'][1]] = 'BP_JTAG_TD_%d' % i
    bp[CHAIN['jtag'][0]] = 'BP_JTAG_TD_%d' % ((i - 1) % SLOTS)
    bp[SPI_CS] = 'S%d_SPI_CS_N' % i
    # c2c ring: each slot sends on row 14 to the receive pins (row 16) of the next slot, slot 5 back to slot 0
    bp['a14'], bp['c14'] = 'BP_C2C%d_P' % i, 'BP_C2C%d_N' % i
    bp['a16'], bp['c16'] = 'BP_C2C%d_P' % ((i - 1) % SLOTS), 'BP_C2C%d_N' % ((i - 1) % SLOTS)
    bp[PRESENT] = 'S%d_PRESENT_N' % i
    for pin, sig in ETH_PINS:
        bp[pin] = 'S%d_ETH_%s' % (i, sig)
    if i == 0:
        for pin, sig in ETH2_PINS:
            bp[pin] = 'S0_ETH2_' + sig
    for bit, pin in enumerate(ADDR):
        if not (i >> bit) & 1:
            bp[pin] = 'GND'
    s.add('Connector:DIN41612_03x32_C_Split', bp, value='SLOT%d' % i, fp=DIN_F, prefix='J')
    # VBUS to the slot through a shunt, measured by an ina226 on the shared i2c bus
    s.add('Device:R', {'1': 'VBUS', '2': 'S%d_VBUS' % i}, value='10m 1%', fp='Resistor_SMD:R_2512_6332Metric', prefix='R')
    a1, a0, addr = INA_ADDR[i]
    s.add('Sensor_Energy:INA226', {'Vin+': 'VBUS', 'Vin-': 'S%d_VBUS' % i, 'Vbus': 'S%d_VBUS' % i, 'VS': '+3V3',
                                   'GND': 'GND', 'SDA': 'BP_SDA', 'SCL': 'BP_SCL', '~{Alert}': 'BP_ALERT_N',
                                   'A1': a1, 'A0': a0}, value='INA226 %s' % addr,
          fp='Package_SO:MSOP-10_3x3mm_P0.5mm', prefix='U')
    C(s, '+3V3', 'GND', '100nF', fp='Capacitor_SMD:C_0603_1608Metric')
    C(s, 'S%d_VBUS' % i, 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')

# after the slots so the existing references keep their numbers. the switch symbol is not in the kicad
# libraries: it is written to a project library next to the output
C0402, R0402 = 'Capacitor_SMD:C_0402_1005Metric', 'Resistor_SMD:R_0402_1005Metric'
C0603, R0603 = 'Capacitor_SMD:C_0603_1608Metric', 'Resistor_SMD:R_0603_1608Metric'
mdi = lambda ports: [(str(SW_MDI[p][k]), '%s%d' % (nm, p), 'passive') for p in ports
                     for k, nm in enumerate(('TXOP', 'TXOM', 'RXIP', 'RXIM'))]
sym = mklib.symbol(
    'IP178G', 'U', 'Package_DFN_QFN:VQFN-68-1EP_8x8mm_P0.4mm_EP4.3x4.3mm',
    left=mdi(range(4)) + [('32', 'OSCI', 'input'), ('33', 'X2', 'output'), ('35', 'RESETB', 'input'),
                          ('37', 'F_POWER_OFF', 'input'), ('38', 'TEST', 'input'),
                          ('40', 'AUTO_FACTORY_TEST', 'input'), ('8', 'BGRES', 'passive'),
                          ('52', 'SCL/MDC', 'passive'), ('53', 'SDA/MDIO', 'passive'),
                          ('22', 'FXSD6/GND', 'passive'), ('34', 'FXSD7/GND', 'passive')],
    right=mdi(range(4, 8)) + [('50', 'LINK_LED0/FX_DUPLEX6', 'passive'), ('49', 'LINK_LED1/FX_DUPLEX7', 'passive'),
                              ('48', 'LINK_LED2/SDATA/COS_DIS', 'passive'),
                              ('47', 'LINK_LED3/SCLK/BF_STM_DIS', 'passive'),
                              ('46', 'LINK_LED4/RSVD_GMAC_FILTER', 'passive'),
                              ('44', 'LINK_LED5/HIGH_PRI[0]', 'passive'), ('43', 'LINK_LED6/HIGH_PRI[1]', 'passive'),
                              ('42', 'LINK_LED7/HIGH_PRI[2]', 'passive'),
                              ('41', 'F_POWER_OFF_LED/VLAN_DIS', 'passive'), ('51', 'WOL_EN', 'passive')],
    top=[('56', 'PVDD_LDO', 'power_in'), ('55', 'VREG_LDO', 'passive'), ('36', 'DVDD', 'power_in'),
         ('54', 'DVDD', 'power_in'), ('21', 'AV10', 'power_in'), ('66', 'AV10', 'power_in'),
         ('3', 'AV33', 'power_in'), ('16', 'AV33', 'power_in'), ('27', 'AV33', 'power_in'),
         ('61', 'AV33', 'power_in'), ('39', 'PVDD', 'power_in'), ('45', 'PVDD', 'power_in'),
         ('11', 'PLLVCC', 'power_in')],
    bottom=[('9', 'BGGND', 'power_in'), ('10', 'PLLGND', 'power_in'), ('69', 'GND', 'power_in')],
    desc='IC Plus IP178G 8-port 10/100 switch with PHYs, QFN-68 8x8. pins from data sheet IP178G-DS-R05')
# the library helper draws a fixed 25 mm body: widen it for the long pin names
SYMW = 30.48
for sub in sym:
    if isinstance(sub, list) and sub[0] == 'symbol':
        for el in sub[2:]:
            if el[0] == 'rectangle':
                el[1][1], el[2][1] = -SYMW, SYMW
            elif el[0] == 'pin' and el[3][3] in (0, 180):
                el[3][1] = -SYMW - 2.54 if el[3][3] == 0 else SYMW + 2.54
# pins from ti data sheet SNAS814A, table 5-1 (PW package)
buf = mklib.symbol(
    'LMK1C1106', 'U', 'Package_SO:TSSOP-14_4.4x5mm_P0.65mm',
    left=[('1', 'CLKIN', 'input'), ('2', '1G', 'input')],
    right=[('3', 'Y0', 'output'), ('14', 'Y1', 'output'), ('11', 'Y2', 'output'), ('13', 'Y3', 'output'),
           ('6', 'Y4', 'output'), ('9', 'Y5', 'output')],
    top=[('5', 'VDD', 'power_in'), ('8', 'VDD', 'power_in'), ('12', 'VDD', 'power_in')],
    bottom=[('4', 'GND', 'power_in'), ('7', 'GND', 'power_in'), ('10', 'GND', 'power_in')],
    desc='TI LMK1C1106 1:6 LVCMOS clock buffer, TSSOP-14. pins from data sheet SNAS814A')
libpath = os.path.join(OUT, PROJECT + '.kicad_sym')
open(libpath, 'w').write(dump(['kicad_symbol_lib', ['version', 20251024], ['generator', Q('kicad_symbol_editor')],
                               ['generator_version', Q('10.0')], sym, buf]) + '\n')
sch.LIBS[PROJECT] = libpath
open(os.path.join(OUT, 'sym-lib-table'), 'w').write(
    '(sym_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.kicad_sym") (options "")'
    ' (descr "backplane custom symbols"))\n)\n' % (PROJECT, PROJECT))

s = d.sheet('ETH', 'ethernet switch, uplink jack', width=420)
s.note('8-port 10/100 unmanaged switch (IP178G, strap defaults, no eeprom). port 1 = uplink jack (magnetics in the jack), ports 2-8 = card ports, no magnetics: 100 nF in series in each line at the switch')
s.note('a card transmits on a7/c7 and receives on a9/c9 (slot 0 second port: a11/c11, a13/c13); the switch rx pair is on the card tx pins and the other way round. termination is inside the switch')
s.note('not in the data sheet, check against the IC Plus reference schematic: the PLLVCC voltage (fed from 3V3 through a bead here) and the jack centre taps (100 nF to ground here; bead to 3V3 not fitted)')
SW33 = '+3V3_SW'
ct = '.ETH_CT'
s.add('Connector:RJ45_Hanrun_HR911105A_Horizontal',
      {'1': 'SW1_TXP', '2': 'SW1_TXN', '3': 'SW1_RXP', '6': 'SW1_RXN', '4': ct, '5': ct,
       '8': 'GND', '9': 'NC', '10': 'NC', '11': 'NC', '12': 'NC', 'SH': 'GND'},
      value='HR911105A', fp='Connector_RJ:RJ45_Hanrun_HR911105A_Horizontal', prefix='J',
      props={'Port': 'ETH UPLINK'})
C(s, ct, 'GND', '100nF', fp=C0603)
s.add('Device:FerriteBead_Small', {'1': ct, '2': SW33}, value='600R@100MHz', fp='Inductor_SMD:L_0805_2012Metric',
      prefix='FB', dnp=True)
# 3V3 for the switch: 0.95 W max (0.29 A) plus the leds, from the bus voltage so the 5 V module keeps its
# 0.5 A for the cards. same drop-in module family as the 5 V one
s.add('Regulator_Linear:L7805', {'1': 'VBUS', '2': 'GND', '3': SW33}, value='R-78E3.3-0.5',
      fp='Converter_DCDC:Converter_DCDC_RECOM_R-78E-0.5_THT', prefix='U')
C(s, 'VBUS', 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
C(s, SW33, 'GND', '10uF', fp='Capacitor_SMD:C_1206_3216Metric')
pins = {56: SW33, 55: '.SW_1V1', 36: '.SW_DVDD', 54: '.SW_DVDD', 21: '.SW_AV10', 66: '.SW_AV10',
        3: SW33, 16: SW33, 27: SW33, 61: SW33, 39: SW33, 45: SW33, 11: '.SW_PLLVCC',
        9: 'GND', 10: 'GND', 69: 'GND', 22: 'GND', 34: 'GND',      # fxsd pins: grounded for copper ports
        38: 'GND', 40: 'GND', 37: SW33,                             # test, factory test off; power key not used
        35: '.SW_RESET_N', 32: '.SW_XI', 33: '.SW_XO', 8: '.SW_BGRES',
        52: 'NC', 53: '.SW_MDIO', 41: 'NC', 51: 'NC'}
for cp, (tp, tn, rp, rn, led) in SW_MDI.items():
    n = 8 - cp
    pins.update({tp: 'SW%d_TXP' % n, tn: 'SW%d_TXN' % n, rp: 'SW%d_RXP' % n, rn: 'SW%d_RXN' % n,
                 led: '.SW_LED%d' % n})
s.add(PROJECT + ':IP178G', pins, value='IP178G', by='num')
# series capacitors of the card ports, crossed over here: switch rx <- card tx, switch tx -> card rx
for n, pre in SW_PORT.items():
    for sw, card in (('RX', 'TX'), ('TX', 'RX')):
        for pol in 'PN':
            C(s, 'SW%d_%s%s' % (n, sw, pol), '%s_%s%s' % (pre, card, pol), '100nF', fp=C0402)
# decoupling: one 100 nF per supply pin; the 1.1 V rail is made by the chip (pin 55) and goes to the core
# and analog pins through a bead each
for net, k in ((SW33, 7), ('.SW_DVDD', 2), ('.SW_AV10', 2), ('.SW_PLLVCC', 1)):
    for _ in range(k):
        C(s, net, 'GND', '100nF', fp=C0402)
C(s, '.SW_1V1', 'GND', '10uF')
C(s, SW33, 'GND', '10uF')
FB(s, '.SW_1V1', '.SW_DVDD')
FB(s, '.SW_1V1', '.SW_AV10')
FB(s, SW33, '.SW_PLLVCC')
R(s, '.SW_BGRES', 'GND', '6.19k 1%', fp=R0402)
R(s, SW33, '.SW_RESET_N', '47k', fp=R0402)
C(s, '.SW_RESET_N', 'GND', '1uF', fp=C0402)
R(s, SW33, '.SW_MDIO', '4.7k', fp=R0402)
C(s, '.SW_MDIO', 'GND', '33pF', fp=C0402)
s.add('Device:Crystal_GND24_Small', {'1': '.SW_XO', '3': '.SW_XI', '2': 'GND', '4': 'GND'},
      value='25MHz 20pF', fp='Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', prefix='Y')
C(s, '.SW_XI', 'GND', '33pF', fp=C0402)
C(s, '.SW_XO', 'GND', '33pF', fp=C0402)
# link leds: the led pins sink current and are straps at reset (all left at their pulled-up defaults)
for n in range(1, 9):
    a = '.SW_LEDA%d' % n
    LED(s, a, SW33, 'GREEN')
    R(s, a, '.SW_LED%d' % n, '1k', fp=R0603)
LED(s, '.SW_LED_PWR', SW33, 'GREEN')
R(s, '.SW_LED_PWR', 'GND', '1k', fp=R0603)

# last sheet so the existing references keep their numbers
s = d.sheet('CLK', 'sync clock: oscillator and 1:6 fan-out', width=420)
s.note('BP_SYNC_CLK: 24.576 MHz 3.3 V CMOS from one oscillator, buffered 1:6, one point-to-point line per slot on a17. 33R series at each buffer output (source termination); the card end is a plain cmos input')
s.note('supply +3V3 (the monitor rail), under 30 mA. 1G pulled up so the outputs are always on')
CK = '.CLK_OSC'
s.add('Oscillator:ASE-xxxMHz', {'EN': '+3V3', 'GND': 'GND', 'OUT': '.CLK_OSC_OUT', 'Vdd': '+3V3'},
      value='24.576MHz 3V3 CMOS', fp='Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm', prefix='X',
      props={'MPN': 'YXC OT322524.576MJBA4SL', 'LCSC': 'C2831388'})
C(s, '+3V3', 'GND', '100nF', fp=C0402)
C(s, '+3V3', 'GND', '10nF', fp=C0402)
R(s, '.CLK_OSC_OUT', CK, '33', fp=R0402)
outs = {'Y%d' % k: '.CLK_Y%d' % k for k in range(6)}
s.add(PROJECT + ':LMK1C1106', dict({'CLKIN': CK, '1G': '.CLK_OE', 'VDD': '+3V3', 'GND': 'GND'}, **outs),
      value='LMK1C1106', by='name', props={'MPN': 'LMK1C1106PWR', 'LCSC': 'C2868240'})
R(s, '+3V3', '.CLK_OE', '10k', fp=R0402)
for _ in range(3):
    C(s, '+3V3', 'GND', '100nF', fp=C0402)
C(s, '+3V3', 'GND', '1uF', fp=C0402)
# buffer output feeding each slot, picked so the six runs leave the package without crossings. 33R at the pin
SLOT_Y = (2, 5, 3, 1, 0, 4)
for k in range(SLOTS):
    R(s, '.CLK_Y%d' % SLOT_Y[k], 'BP_SYNC_CLK_S%d' % k, '33', fp=R0402)

# slot select and card detect: one 16-bit i2c expander, bit n of each port belongs to slot n
s = d.sheet('SLOTIO', 'per-slot lines: SPI chip select and card present', width=420)
s.note('TCA9555 at %s on the backplane i2c bus (A2 = A1 = high, A0 = low). port 0 bit n = SPI chip select of slot n (active low, output). port 1 bit n = card present of slot n (input, a card ties the pin to ground). every pin has a 100k pull-up inside the part and starts as an input, so chip selects idle high and an empty slot reads 1' % EXP_ADDR)
s.note('interrupt output not used. supply +3V3 (the monitor rail)')
xp = {'1': 'NC', '2': '+3V3', '3': '+3V3', '10': 'NC', '11': 'NC', '12': 'GND', '19': 'NC', '20': 'NC',
      '21': 'GND', '22': 'BP_SCL', '23': 'BP_SDA', '24': '+3V3'}
for k in range(SLOTS):
    xp[str(4 + k)] = 'S%d_SPI_CS_N' % k
    xp[str(13 + k)] = 'S%d_PRESENT_N' % k
s.add('Interface_Expansion:TCA9555PWR', xp, value='TCA9555 ' + EXP_ADDR, fp='Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm',
      prefix='U', by='number', props={'MPN': 'TCA9555PWR'})
C(s, '+3V3', 'GND', '100nF', fp=C0603)
# rail test points, bare 1.5 mm pads on copper that already carries the rail
for rail in ('GND', 'VBUS', '+5V', '+3V3', '+3V3_SW'):
    s.add('Connector:TestPoint', {'1': rail}, value='TP ' + rail.lstrip('+'), fp='TestPoint:TestPoint_Pad_D1.5mm', prefix='TP')

sch.write(d, OUT)
sf = os.path.join(OUT, PROJECT + '.kicad_sch')
subprocess.run(['kicad-cli', 'sch', 'erc', '--severity-all', '-o', os.path.join(OUT, 'erc.rpt'), sf], check=False, capture_output=True)
subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '-o', os.path.join(OUT, 'out.net'), sf], check=True, capture_output=True)
nets, comps = netlist(os.path.join(OUT, 'out.net'))
where = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
bad = [(k, n, where.get(k)) for k, n in d.expect.items() if where.get(k) is None or (not n.startswith('.') and where.get(k).split('/')[-1] != n.split('/')[-1])]
print('components: %d, nets: %d, expected pins: %d, mismatches: %d %s' % (len(comps), len(nets), len(d.expect), len(bad), bad[:5]))
