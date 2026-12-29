from dcommon import C, R, reserve


def ffc_pins():
    # 40-pin 0.5 mm ffc, ground-pair-ground: pin 1 gnd, 8 pairs (p, n, gnd), 8 single-ended with a gnd after
    # every two, then 3v3, 3v3 and fused 5v
    m = {'1': 'GND'}
    pin = 2
    for k in range(8):
        name = 'FFC_CLK' if k == 7 else 'FFC_D%d' % k
        m[str(pin)], m[str(pin + 1)], m[str(pin + 2)] = name + '_P', name + '_N', 'GND'
        pin += 3
    for k in range(0, 8, 2):
        m[str(pin)], m[str(pin + 1)], m[str(pin + 2)] = 'FFC_IO%d' % k, 'FFC_IO%d' % (k + 1), 'GND'
        pin += 3
    m.update({'38': '+3V3', '39': '+3V3', '40': '+5V_FFC', 'MP': 'GND'})
    return m


def build(d):
    s = d.sheet('MEZZ', 'FFC fast port, Pmod C, DIN 41612 backplane (provisional)', width=760)
    s.note('J20: 40-pin 0.5 mm FFC fast port on FPGA bank 16 (3V3): 7 data pairs + 1 clock pair (MRCC), 8 single-ended, GND between pairs')
    s.note('Bank 16 VCCO is 3.3 V: LVDS_25 inputs only (no internal DIFF_TERM, terminate externally); outputs as TMDS_33 or LVCMOS33')
    s.note('5V on the FFC through a 0.5 A polyfuse. Pmod C (J25, top side): Digilent 12-pin host, 33R series on the FPGA side')
    s.note('DIN 41612 3x32 backplane pinout is PROVISIONAL (12V in/out shared with barrel jack, CAN-FD, global reset and alert). Use one 12V source at a time')
    s.note('DIN a28/c28 = -12V and a30/c30 = +5V are reserved for other cards and left unconnected here (do not back-feed this board)')
    s.add('Connector_Generic_MountingPin:Conn_01x40_MountingPin', ffc_pins(), value='FFC 40p 0.5mm FH12-40S-0.5SH',
          fp='Connector_FFC-FPC:Hirose_FH12-40S-0.5SH_1x40-1MP_P0.50mm_Horizontal', ref='J20')
    s.add('Device:Polyfuse_Small', {'1': '+5V', '2': '+5V_FFC'}, value='0.5A hold 0805',
          fp='Fuse:Fuse_0805_2012Metric', ref='F3')
    s.pwr_flag('+5V_FFC', 355.6, 12.7)
    # vita sideband pull-ups and site decoupling were dropped; their references stay reserved
    reserve(s, R=3, C=10)

    # pmod c: pmod pin k top row -> fp 2k-1, bottom row -> fp 2k (digilent io1-4 / io5-8 = pmod_io0-3 / 4-7)
    # vertical smd socket: the front edge is full, and smd pads keep the inner-layer routing under it
    top = ['PMOD_IO0', 'PMOD_IO1', 'PMOD_IO2', 'PMOD_IO3', 'GND', '+3V3']
    bot = ['PMOD_IO4', 'PMOD_IO5', 'PMOD_IO6', 'PMOD_IO7', 'GND', '+3V3']
    nets = {}
    for k in range(6):
        nets[str(2 * k + 1)] = top[k]
        nets[str(2 * k + 2)] = bot[k]
    s.add('Connector_Generic:Conn_02x06_Odd_Even', nets, value='PMODC',
          fp='Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical_SMD', ref='J25')
    for k in range(8):
        R(s, 'PMOD_IO%d_F' % k, 'PMOD_IO%d' % k, '33', ref='R%d' % (147 + k))

    # backplane, provisional
    bp = {}
    for r in 'abc':
        for i in range(1, 33):
            bp['%s%d' % (r, i)] = 'NC'
    for r in 'abc':
        for i in (1, 2):
            bp['%s%d' % (r, i)] = '+12V_JACK'
        for i in (3, 32):
            bp['%s%d' % (r, i)] = 'GND'
    for i in range(4, 32, 2):
        bp['b%d' % i] = 'GND'
    # backplane: can-fd control bus, plus a global reset (driven by the stm32, open drain) and a shared
    # alert line any card can pull low. audio goes card to card over coax, not the backplane
    bp.update({'c5': 'BP_CANH', 'c6': 'BP_CANL', 'a15': 'BP_RESET_N', 'c15': 'BP_ALERT_N',
               # from the fpga (3V3): a shared time base for every card, and three general link lines
               'a17': 'BP_SYNC_CLK', 'c17': 'BP_SYNC', 'a19': 'BP_LINK0', 'c19': 'BP_LINK1', 'a21': 'BP_LINK2',
               # rs-485 pair (half duplex, driven from the fpga), the stm32's i2c1 for the backplane's slot
               # monitors, and the slot address read on the expander's spare pins
               'a23': 'BP_RS485_A', 'c23': 'BP_RS485_B', 'a25': 'I2C1_SDA', 'c25': 'I2C1_SCL',
               'a27': 'IOX_P14', 'c27': 'IOX_P15', 'a29': 'IOX_P16',
               # 10/100 link to the backplane switch, from port 2 of the ethernet switch chip
               'a7': 'BP_ETH_TXP', 'c7': 'BP_ETH_TXN', 'a9': 'BP_ETH_RXP', 'c9': 'BP_ETH_RXN'})
    # card present: tied to ground here, read by the expander on the backplane
    bp['c29'] = 'GND'
    s.add('Interface_UART:MAX3485', {'RO': 'BP_RS485_RX', '~{RE}': 'BP_RS485_DE', 'DE': 'BP_RS485_DE', 'DI': 'BP_RS485_TX',
                                     'GND': 'GND', 'A': 'BP_RS485_A', 'B': 'BP_RS485_B', 'VCC': '+3V3'},
          value='MAX3485', fp='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', ref='U201')
    C(s, '+3V3', 'GND', '100nF', ref='C310')
    R(s, 'BP_RS485_DE', 'GND', '10k', ref='R143')     # receiver enabled, driver off until the fpga is configured
    for k, n in enumerate(('IOX_P14', 'IOX_P15', 'IOX_P16')):
        R(s, n, '+3V3', '10k', ref='R%d' % (144 + k))  # slot address: the backplane grounds the 0 bits
    R(s, 'BP_RESET_N', '+3V3', '10k', ref='R141')
    R(s, 'BP_ALERT_N', '+3V3', '10k', ref='R142')
    s.add('Connector:DIN41612_03x32_C_Split', bp, value='DIN41612 C 3x32 BACKPLANE',
          fp='Connector_DIN:DIN41612_C_3x32_Male_Horizontal_THT', prefix='J')
    # the two vita module standoffs went with the site, references reserved
    reserve(s, H=2)
    return s
