import json
import os
import re

import sch
from dcommon import C, FB, R, decap, header, button, led_to_gnd, reserve, tp, MIPI10, OSC3225, C0201, C1210, C1206

LIB = ('FPGA_Xilinx_Artix7', 'XC7A100T-FGG484')
LIBID = 'FPGA_Xilinx_Artix7:XC7A100T-FGG484'


FMC_A_LANES = {'G20': 'FMC_A6', 'H20': 'FMC_A7', 'H18': 'FMC_A8', 'G18': 'FMC_A18', 'H17': 'FMC_A17', 'J16': 'FMC_A16', 'J22': 'FMC_A10', 'K22': 'FMC_A11', 'G16': 'FMC_A0', 'G15': 'FMC_A5', 'H15': 'FMC_A1', 'G13': 'FMC_A4'}

# later lane work: nets moved to other balls, applied in order after the lists above (net, old ball, new ball)
FMC_MOVES = [('FMC_A9', 'K21', 'J20'), ('FMC_D29', 'N14', 'J21'), ('FMC_A1', 'H15', 'K21'), ('FMC_A0', 'G16', 'L21'), ('FMC_A4', 'G13', 'L20'),
             ('FMC_NBL2', 'N15', 'E17'), ('FMC_NBL3', 'N17', 'J17'), ('FMC_D28', 'N13', 'K19'), ('FMC_D30', 'P16', 'K17'), ('FMC_D31', 'P17', 'K16'), ('FMC_A6', 'G20', 'L18'), ('FMC_A7', 'H20', 'M20'), ('FMC_A8', 'H18', 'N19'),
             ('FMC_D25', 'AA18', 'W15'), ('FMC_A13', 'H13', 'AA18'), ('FMC_D25', 'W15', 'H13'), ('FMC_D24', 'AB18', 'W15'), ('FMC_A12', 'H14', 'AB18'), ('FMC_D24', 'W15', 'H14'), ('FMC_A14', 'J15', 'V18'), ('FMC_D23', 'W17', 'W15'), ('FMC_A15', 'J14', 'W17'), ('FMC_D23', 'W15', 'J14'), ('FMC_D26', 'U17', 'W15'), ('FMC_D21', 'T18', 'U17'), ('FMC_D26', 'W15', 'T18'), ('FMC_D27', 'U18', 'W16'),
             ('FMC_D20', 'R16', 'U18'), ('FMC_D18', 'R18', 'U16'),
             ('FMC_NE1', 'V22', 'T16'), ('FMC_CLK', 'W19', 'U15'), ('FMC_D26', 'T18', 'W15'), ('FMC_D23', 'J14', 'V14'),
             ('FMC_D25', 'H13', 'N13'), ('FMC_D24', 'H14', 'V15'),
             ('FMC_A6', 'L18', 'L16'), ('FMC_A3', 'H22', 'L18'),
             ('BP_RS485_TX', 'M22', 'H22'), ('FMC_NBL0', 'T19', 'M22'),
             ('FMC_D16', 'P15', 'W19'), ('FMC_D24', 'V15', 'T15'), ('FMC_D22', 'R14', 'V15'),
             ('FMC_D19', 'R17', 'P15'), ('FMC_NWE', 'Y21', 'R17'), ('PMODA_IO1', 'Y17', 'Y21'), ('FMC_D18', 'U16', 'Y17'), ('FMC_NWAIT', 'U20', 'U16'),
             ('FMC_A6', 'L16', 'M18'), ('FMC_NBL1', 'P20', 'L16'), ('FMC_A9', 'J20', 'T19'),
             ('FMC_D25', 'N13', 'R14'), ('FMC_NOE', 'V20', 'N13'),
             ('FMC_D10', 'W22', 'V22'), ('FMC_D16', 'W19', 'W22'), ('FMC_D17', 'P14', 'W19'),
             ('FPGA_IRQ0', 'AB20', 'V20'), ('FMC_D19', 'P15', 'AB20'),
             ('FPGA_LED1', 'F1', 'G4'), ('PMOD_IO2_F', 'B18', 'E16'), ('SC_UART_RX', 'C15', 'F3'), ('SFP0_MOD_ABS', 'V10', 'J6'), ('SFP0_TX_FAULT', 'Y11', 'G16'), ('SFP1_MOD_ABS', 'V13', 'L4'), ('PMOD_IO1_F', 'B20', 'G20')]

def _pins():
    node = sch.flat(*LIB)
    out = []
    for u in sch.nunits(node):
        ps, _ = sch.geom(node, u)
        for p in ps:
            p['unit'] = u
            out.append(p)
    return out


PINS = _pins()
BYNAME = {p['name']: p['num'] for p in PINS}


def io(bank, pat):
    r = [n for n in BYNAME if n.startswith('IO_') and n.endswith('_%d' % bank) and re.search(pat, n)]
    if len(r) != 1:
        raise ValueError('io %s %s -> %s' % (bank, pat, r))
    return BYNAME[r[0]]


def pair(bank, n):
    return io(bank, r'^IO_L%dP_' % n), io(bank, r'^IO_L%dN_' % n)


def bank_balls(bank):
    l = [n for n in BYNAME if n.startswith('IO_') and n.endswith('_%d' % bank)]

    def key(n):
        m = re.match(r'IO_L?(\d+)([PN]?)', n)
        return (int(m.group(1)), m.group(2))
    return [BYNAME[n] for n in sorted(l, key=key)]


# ffc fast port (j20) and pmod c on bank 16, the corner nearest the connector. the single-ended lines take the
# row-a balls straight below their ffc pins; the pairs leave the east edge (southern rows to the eastern pins,
# so nothing crosses), ffc_clk on the l12 mrcc pair. pair nets get _P/_N on io_l<n>p/n
FFC_PAIRS = [('FFC_D0', 24), ('FFC_D1', 18), ('FFC_D2', 14), ('FFC_D3', 23), ('FFC_D4', 22), ('FFC_D5', 19),
             ('FFC_D6', 20), ('FFC_CLK', 12)]
FFC_SE = [('FFC_IO0', r'^IO_L21N_'), ('FFC_IO1', r'^IO_L16N_'), ('FFC_IO2', r'^IO_L17N_'), ('FFC_IO3', r'^IO_L17P_'),
          ('FFC_IO4', r'^IO_L9N_'), ('FFC_IO5', r'^IO_L9P_'), ('FFC_IO6', r'^IO_L10N_'), ('FFC_IO7', r'^IO_L10P_')]
PMOD_IO = [('PMOD_IO0_F', r'^IO_L21P_'), ('PMOD_IO1_F', r'^IO_L16P_'), ('PMOD_IO2_F', r'^IO_L11N_'),
           ('PMOD_IO3_F', r'^IO_L11P_'), ('PMOD_IO4_F', r'^IO_L13N_'), ('PMOD_IO5_F', r'^IO_L13P_'),
           ('PMOD_IO6_F', r'^IO_25_'), ('PMOD_IO7_F', r'^IO_L15N_')]

SFP_WEST = {'SFP0_TX_DIS': 'A1', 'SFP0_SDA': 'B1', 'SFP0_SCL': 'D1',
            'SFP1_TX_FAULT': 'J1', 'SFP1_TX_DIS': 'K1', 'SFP1_SDA': 'L1', 'SFP1_LOS': 'M1'}

# soft core debug headers sit north of the fpga: free bank-16 balls on rows b and c. the status leds sit
# west of it: free outer bank-35 balls
DEBUG_NORTH = {'SC_SWDIO': 'B13', 'SC_SWCLK': 'C13', 'SC_SWO': 'C14', 'SC_NRST': 'B15',
               'SC_UART_RX': 'C15', 'SC_UART_TX': 'B16'}
LED_WEST = {'FPGA_LED0': 'E1', 'FPGA_LED1': 'F1', 'FPGA_LED2': 'G1', 'FPGA_LED3': 'G2'}
# the backplane rs-485 transceiver sits north-east of the fpga: free outer bank-15 balls on the east edge,
# chosen so all three leave the ball field
BP_EAST = {'BP_RS485_DE': 'M21', 'BP_RS485_TX': 'M22', 'BP_RS485_RX': 'N22'}
# osc_ctrl panel (j26, north-west on the bottom side). the two muxes share one address: j26 ties sel_an to sel_bn,
# so the fpga drives four selects. three sit on free west bank-35 balls that still had an escape (via in pad or
# a dogbone site); the west corner was full after those, so osc_sel0 is on bank 16 (d15, via in pad) and leaves
# north. both mux outputs go to xadc auxiliary pairs (p side divided signal, n side gnd at the ball)
OSC_WEST = {'OSC_MUXB_AD': 'C2', 'OSC_SEL3': 'E2', 'OSC_SEL2': 'E3', 'OSC_MUXA_AD': 'K2', 'OSC_SEL1': 'M3',
            'OSC_SEL0': 'D15'}
OSC_VAUXN = ['B2', 'J2']  # io_l2n_t0_ad12n_35 (vaux12), io_l9n_t1_dqs_ad7n_35 (vaux7)


def osc_pins():
    # same 20-pin order as the panel's j5, pin 1 to pin 1; sel_a<n> (pins 2-5) and sel_b<n> (12-15) share osc_sel<n>
    m = {'1': 'GND', '6': 'GND', '7': 'OSC_MUXA', '8': 'GND', '9': '+3V3_OSC', '10': 'GND', '11': 'GND',
         '16': 'GND', '17': 'OSC_MUXB', '18': 'GND', '19': '+3V3_OSC', '20': 'GND', 'MP': 'GND'}
    for k in range(4):
        m[str(2 + k)] = m[str(12 + k)] = 'OSC_SEL%d' % k
    return m


def plan():
    m = {}

    # fmc layout swap (fmcswap.py): within d16-d31, a0-a18 and the controls, nets follow the
    # crossing-free pairing with the stm32 pins. d0-d15, fmc_clk and config pins are fixed
    fsw = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fmc_swap.json')
    fswap = json.load(open(fsw)) if os.path.exists(fsw) else {}

    def put(ball, net):
        net = fswap.get(net, net)
        if ball in m:
            raise ValueError('ball %s used twice (%s, %s)' % (ball, m[ball], net))
        m[ball] = net

    # bank 14: fmc data on selectmap d00-d31, controls
    for i in range(32):
        put(io(14, r'_D%02d(_|$)' % i), 'FMC_D%d' % i)
    put(io(14, 'CSI_B'), 'FPGA_CSI_B')
    put(io(14, 'RDWR_B'), 'FPGA_RDWR_B')
    put(io(14, 'PUDC_B'), 'FPGA_PUDC_B')
    put(io(14, r'^IO_L12P_'), 'FMC_CLK')
    put(io(14, r'^IO_0_'), 'FMC_NOE')
    put(io(14, r'^IO_25_'), 'FMC_NWE')
    put(io(14, 'EMCCLK'), 'FMC_NE1')
    put(io(14, 'FCS_B'), 'FMC_NWAIT')
    put(io(14, 'DOUT_CSO_B'), 'FPGA_IRQ0')
    put(io(14, r'^IO_L9P_'), 'FMC_NBL0')
    put(io(14, r'^IO_L21P_'), 'FMC_NBL1')
    put(io(14, r'^IO_L11N_'), 'FMC_NBL2')
    put(io(14, r'^IO_L11P_'), 'FMC_NBL3')
    put(io(14, r'^IO_L12N_'), 'FPGA_RST_N')
    put(io(14, r'^IO_L13P_'), 'MCU_UART_TX')
    put(io(14, r'^IO_L13N_'), 'MCU_UART_RX')
    put(io(14, r'^IO_L14N_'), 'FPGA_IRQ1')

    # bank 15: clocks, fmc address, irqs, backplane sync clock / pulse and three link lines
    # bp_sync_clk is an input from the backplane oscillator, so it sits on the p side of a clock-capable pair
    put(io(15, r'^IO_L12P_'), 'SYSCLK_100M')
    put(io(15, r'^IO_L13P_'), 'AUD_CLK_48K')
    # 44.1 khz family clock on the west edge, next to its oscillator (x3, back side)
    put(io(35, r'^IO_L11P_'), 'AUD_CLK_44K')
    # the debug, led and rs-485 nets moved to DEBUG_NORTH / LED_WEST / BP_EAST; their old slots stay empty so
    # nothing shifts
    sigs = ['FMC_A%d' % i for i in range(19)] + [None, None, None,
                                                 None, None, None, 'BP_SYNC_CLK',
                                                 None, None,
                                                 None, None, None, None,
                                                 None, 'BP_SYNC', 'BP_LINK0', 'BP_LINK1', 'BP_LINK2']
    # l11p (the old aud_clk_44k ball) stays out of the list so the balls after it keep their nets
    free = [b for b in bank_balls(15) if b not in m and b != io(15, r'^IO_L11P_')]
    for b, n in zip(free, sigs):
        if n:
            put(b, n)
    # fmc address balls follow the routed lane order (2026-12-29, gen/fmc_addr_balls.py); bank 15 only, data balls are fixed
    for b, n in FMC_A_LANES.items():
        m[b] = n
    for n, old, new in FMC_MOVES:
        m.pop(old, None)
        m[new] = n
    for n, b in list(DEBUG_NORTH.items()) + list(LED_WEST.items()) + list(BP_EAST.items()):
        put(b, n)
    for n, b in OSC_WEST.items():
        put(b, n)
    for b in OSC_VAUXN:
        put(b, 'GND')

    # bank 13: pmods, audio dac, sfp sideband
    sigs = (['PMODA_IO%d' % i for i in range(1, 9)] + ['PMODB_IO%d' % i for i in range(1, 9)] +
            ['AUD_DAC_MCLK', 'AUD_DAC_SCLK', 'AUD_DAC_LRCK', 'AUD_DAC_SDIN'])
    for k in (0, 1):
        sigs += ['SFP%d_%s' % (k, x) for x in ('MOD_ABS', 'LOS', 'TX_FAULT', 'TX_DIS', 'SCL', 'SDA')]
    for b, n in zip(bank_balls(13), sigs):
        if n not in SFP_WEST:
            put(b, n)
    # sfp sideband lines that could not leave bank 13: outer west balls of bank 35, which face the cages,
    # in the order of the cage pins so nothing crosses
    for n, b in SFP_WEST.items():
        put(b, n)

    # bank 34: ddr3l x16
    ddr = {
        # t0 data byte 0, t1 data byte 1, t2 and t3 addr/cmd (ck in t3 so io_25 may carry odt)
        1: ('DDR_DQ0', 'DDR_DQ1'), 2: ('DDR_DQ2', 'DDR_DQ3'), 3: ('DDR_DQS0_P', 'DDR_DQS0_N'),
        4: ('DDR_DQ4', 'DDR_DQ5'), 5: ('DDR_DQ6', 'DDR_DQ7'), 6: ('DDR_DM0', None),
        7: ('DDR_DQ8', 'DDR_DQ9'), 8: ('DDR_DQ10', 'DDR_DQ11'), 9: ('DDR_DQS1_P', 'DDR_DQS1_N'),
        10: ('DDR_DQ12', 'DDR_DQ13'), 11: ('DDR_DQ14', 'DDR_DQ15'), 12: ('DDR_DM1', None),
        13: ('DDR_A10', 'DDR_A11'), 14: ('DDR_A12', 'DDR_A13'), 15: ('DDR_A14', 'DDR_BA0'),
        16: ('DDR_BA1', 'DDR_BA2'), 17: ('DDR_RAS_N', 'DDR_CAS_N'), 18: ('DDR_WE_N', 'DDR_CKE'),
        19: ('DDR_A0', 'DDR_A1'), 20: ('DDR_A2', 'DDR_A3'), 21: ('DDR_CK_P', 'DDR_CK_N'),
        22: ('DDR_A4', 'DDR_A5'), 23: ('DDR_A6', 'DDR_A7'), 24: ('DDR_A8', 'DDR_A9'),
    }
    # layout pin swap (swap.py): whole bytes, dq bits within a byte and addr/cmd among the addr/cmd
    # balls are re-paired so the bus to the dram runs without crossings. the map is relative to the
    # table above; dqs, ck, dm, odt and reset keep their pins, so the mig pin rules still hold
    sw = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ddr_swap.json')
    if os.path.exists(sw):
        swap = json.load(open(sw))
        ddr = {n: tuple(swap.get(x, x) if x else x for x in v) for n, v in ddr.items()}
    for n, (pn, nn) in ddr.items():
        bp, bn = pair(34, n)
        if pn:
            put(bp, pn)
        if nn:
            put(bn, nn)
    # odt is length-matched to ck, reset is not: odt takes the single pin nearer the dram
    put(io(34, r'^IO_0_'), 'DDR_ODT')
    put(io(34, r'^IO_25_'), 'DDR_RESET_N')

    # bank 16 (3V3): ffc fast port and pmod c, on the balls nearest the connectors (north-east corner).
    # pairs are true io_l<n>p/n pairs, ordered east to west like the ffc pins; ffc_clk on the mrcc pair
    for net, n in FFC_PAIRS:
        bp, bn = pair(16, n)
        put(bp, net + '_P')
        put(bn, net + '_N')
    for net, pat in FFC_SE + PMOD_IO:
        put(io(16, pat), net)

    # gtp quad 216
    gtp = {'MGTPTXP0_216': 'GTP0_TX_P', 'MGTPTXN0_216': 'GTP0_TX_N', 'MGTPRXP0_216': 'GTP0_RX_P',
           'MGTPRXN0_216': 'GTP0_RX_N', 'MGTPTXP1_216': 'GTP1_TX_P', 'MGTPTXN1_216': 'GTP1_TX_N',
           'MGTPRXP1_216': 'GTP1_RX_P', 'MGTPRXN1_216': 'GTP1_RX_N',
           'MGTPTXP2_216': 'GTP2_TX_P', 'MGTPTXN2_216': 'GTP2_TX_N',
           'MGTREFCLK0P_216': 'GTP_REFCLK0_P', 'MGTREFCLK0N_216': 'GTP_REFCLK0_N',
           'MGTRREF_216': 'GTP_RREF'}
    # lanes 2 and 3 and refclk1 are unused (ug482 table 5-6, partially used quad): rx to gnd, tx and
    # refclk floating
    gtp.update({'MGTPTXP2_216': 'NC', 'MGTPTXN2_216': 'NC', 'MGTPRXP2_216': 'GND', 'MGTPRXN2_216': 'GND',
                'MGTPTXP3_216': 'NC', 'MGTPTXN3_216': 'NC', 'MGTPRXP3_216': 'GND', 'MGTPRXN3_216': 'GND',
                'MGTREFCLK1P_216': 'NC', 'MGTREFCLK1N_216': 'NC'})
    for nm, net in gtp.items():
        put(BYNAME[nm], net)

    # flexible-net ball remap (flexmove.py): a low-speed net may move to any free 3.3 V io ball, chosen so
    # it can escape the ball field toward where it goes
    rsw = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ball_remap.json')
    if os.path.exists(rsw):
        for net, ball in json.load(open(rsw)).items():
            for b0 in [b0 for b0, nn in m.items() if nn == net]:
                del m[b0]
            if ball in m:
                raise ValueError('remap: ball %s already carries %s' % (ball, m[ball]))
            m[ball] = net

    # config bank 0 and power
    cfg = {'CCLK_0': 'FPGA_CCLK', 'PROGRAM_B_0': 'FPGA_PROGRAM_B', 'INIT_B_0': 'FPGA_INIT_B',
           'DONE_0': 'FPGA_DONE', 'M0_0': 'FPGA_M0', 'M1_0': 'FPGA_M1', 'M2_0': 'FPGA_M2', 'CFGBVS_0': '+3V3',
           'TCK_0': 'FPGA_TCK', 'TMS_0': 'FPGA_TMS', 'TDI_0': 'FPGA_TDI', 'TDO_0': 'FPGA_TDO',
           'VREFP_0': 'GNDADC', 'VREFN_0': 'GNDADC', 'VP_0': 'GNDADC', 'VN_0': 'GNDADC',
           'DXP_0': 'GND', 'DXN_0': 'GND', 'VCCBATT_0': 'GND', 'VCCADC_0': 'VCCADC', 'GNDADC_0': 'GNDADC'}
    for nm, net in cfg.items():
        put(BYNAME[nm], net)
    vcco = {'0': '+3V3', '13': '+3V3', '14': '+3V3', '15': '+3V3', '34': '+1V35', '35': '+3V3', '16': '+3V3'}
    for p in PINS:
        n = p['name']
        if p['num'] in m:
            continue
        if n.startswith('VCCO_'):
            m[p['num']] = vcco[n.split('_')[1]]
        elif n in ('VCCINT', 'VCCBRAM'):
            m[p['num']] = '+1V0'
        elif n == 'VCCAUX':
            m[p['num']] = '+1V8'
        elif n == 'MGTAVCC':
            m[p['num']] = '+1V0_MGT'
        elif n == 'MGTAVTT':
            m[p['num']] = '+1V2_MGT'
        elif n == 'GND':
            m[p['num']] = 'GND'
        elif n.startswith('IO_'):
            m[p['num']] = 'NC'
        else:
            raise ValueError('unplanned fpga pin %s %s' % (p['num'], n))
    return m


PLAN = plan()


def units_of(pred):
    return sorted({p['unit'] for p in PINS if pred(p)})


def build_banks(d):
    s = d.sheet('FPGA_BANKS', 'XC7A100T-2FGG484 IO banks', width=900)
    s.note('Bank 14 (3V3): FMC D0-D31 on SelectMAP D00-D31, FMC controls, CSI_B/RDWR_B. Bank 15 (3V3): FMC A0-A18, clocks, debug')
    s.note('Bank 13 (3V3): Pmods, audio DAC, SFP sideband. Bank 34 (1V35): DDR3L x16, internal VREF. Bank 16 (3V3): FFC fast port, Pmod C. Bank 35 (3V3): unused')
    s.note('DDR3: data T0/T1, addr/cmd T2/T3 + IO_0 (ODT), RESET_N IO_25, CS_N tied low (MIG chip select off). Checked vs UG586 rules')
    s.add(LIBID, PLAN, value='XC7A100T-2FGG484I', fp='Package_BGA:Xilinx_FGG484', ref='U100', units=[1, 2, 3])
    # ug483 table 2-2: per bank 2x4.7u + 4x0.47u, one 47u per same-voltage group of up to 4 banks
    # the third group (banks 16/35) was vadj; it keeps its parts and now sits on +3V3
    for net, n in (('+3V3', 3), ('+1V35', 1), ('+3V3', 2)):
        decap(s, net, ['47uF'])
        for _ in range(n):
            decap(s, net, ['4.7uF', '4.7uF', '470nF', '470nF', '470nF', '470nF'])
    R(s, 'FPGA_PUDC_B', '+3V3', '1k')
    return s


def build_cfg(d):
    s = d.sheet('FPGA_CFG', 'FPGA configuration, JTAG, core power, XADC', width=560)
    s.note('Slave SelectMAP (M[2:0]=110) driven by STM32: PROGRAM_B/INIT_B/DONE/CCLK/CSI_B/RDWR_B + FMC D0-D15')
    s.note('JTAG always available (Xilinx 2x7 2mm + 6-pin 0.1in). Bitstream golden/apps live in STM32 QSPI flash')
    s.add(LIBID, PLAN, value='XC7A100T-2FGG484I', fp='Package_BGA:Xilinx_FGG484', ref='U100', units=[6, 7])
    R(s, 'FPGA_M2', '+3V3', '1k')
    R(s, 'FPGA_M1', '+3V3', '1k')
    R(s, 'FPGA_M0', 'GND', '1k')
    R(s, 'FPGA_PROGRAM_B', '+3V3', '4.7k')
    R(s, 'FPGA_INIT_B', '+3V3', '4.7k')
    R(s, 'FPGA_DONE', '+3V3', '330')
    R(s, 'FPGA_CSI_B', '+3V3', '4.7k')
    R(s, 'FPGA_RDWR_B', '+3V3', '4.7k')
    button(s, 'FPGA_PROGRAM_B', 'GND', 'FPGA_PROG')
    s.add('Transistor_FET:2N7002', {'G': 'FPGA_DONE', 'S': 'GND', 'D': '.DONE_LED_K'}, value='2N7002', prefix='Q')
    s.add('Device:LED_Small', {'1': '.DONE_LED_K', '2': '.DONE_LED_A'}, value='GREEN DONE',
          fp='LED_SMD:LED_0603_1608Metric', prefix='D')
    R(s, '.DONE_LED_A', '+3V3', '1k')
    tp(s, 'FPGA_DONE', 'DONE')
    tp(s, 'FPGA_INIT_B', 'INIT')
    # jtag: one 1x6 header (digilent hs2 / ftdi pinout); the xilinx 2x7 was dropped, its j number kept
    reserve(s, J=1)
    header(s, ['+3V3', 'GND', 'FPGA_TCK', 'FPGA_TDO', 'FPGA_TDI', 'FPGA_TMS'], value='FPGA_JTAG 6p')
    R(s, 'FPGA_TMS', '+3V3', '10k')
    # core rails
    # ug483 table 2-2 for xc7a100t fgg484
    C(s, '+1V0', 'GND', '330uF 2.5V polymer', fp='Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D')
    decap(s, '+1V0', ['4.7uF'] * 6 + ['470nF'] * 8)
    decap(s, '+1V0', ['100uF', '470nF', '470nF'])  # vccbram pins
    decap(s, '+1V8', ['47uF'] + ['4.7uF'] * 3 + ['470nF'] * 5)
    decap(s, '+3V3', ['47uF'])  # vcco_0
    FB(s, '+1V8', 'VCCADC')
    decap(s, 'VCCADC', ['10uF', '100nF'], gnd='GNDADC')
    FB(s, 'GNDADC', 'GND')
    s.pwr_flag('VCCADC', 330.2, 12.7)
    s.pwr_flag('GNDADC', 342.9, 12.7)
    return s


def build_io(d):
    s = d.sheet('FPGA_IO', 'FPGA clocks, Pmods, LEDs, buttons, soft-core debug, OSC_CTRL panel', width=560)
    s.note('Soft core SWD on MIPI-10 (Black Magic Probe) and FTDI-pinout UART, both on FPGA user IO (bank 16)')
    s.note('Pmods are Digilent-compatible 12-pin hosts (3V3), vertical sockets (front panel is the only rack-accessible edge). Audio MCLK families: 24.576 / 22.5792 MHz')
    for net, freq in (('SYSCLK_100M', '100MHz'), ('AUD_CLK_48K', '24.576MHz'), ('AUD_CLK_44K', '22.5792MHz')):
        s.add('Oscillator:SiT8008xx-1x-xxE', {'OE': '+3V3', 'GND': 'GND', 'OUT': net, 'Vdd': '+3V3'},
              value='%s 3V3 CMOS' % freq, fp=OSC3225, prefix='X')
        C(s, '+3V3', 'GND', '100nF')
    for i in range(4):
        led_to_gnd(s, 'FPGA_LED%d' % i, 'GREEN', '1k')
    # the two fpga user buttons were removed; their reference numbers stay reserved. the first pull-down
    # slot now holds FPGA_RST_N low while the stm32 (which drives it) is itself in reset
    s.d.ref('SW')
    R(s, 'FPGA_RST_N', 'GND', '10k')
    s.d.ref('SW')
    s.d.ref('R')
    s.add('Connector:Conn_ARM_JTAG_SWD_10',
          {'1': '+3V3', '2': 'SC_SWDIO', '3': 'GND', '4': 'SC_SWCLK', '5': 'GND', '6': 'SC_SWO', '8': 'NC',
           '9': 'GND', '10': 'SC_NRST'}, value='SOFTCORE_SWD MIPI-10', fp=MIPI10, prefix='J')
    R(s, 'SC_NRST', '+3V3', '10k')
    header(s, ['GND', 'NC', 'NC', 'SC_UART_RX', 'SC_UART_TX', 'NC'], value='SOFTCORE_UART FTDI')
    for pm in ('PMODA', 'PMODB'):
        # pmod pin k top row -> fp 2k-1, bottom row -> fp 2k
        nets = {}
        top = ['%s_IO1' % pm, '%s_IO2' % pm, '%s_IO3' % pm, '%s_IO4' % pm, 'GND', '+3V3']
        bot = ['%s_IO5' % pm, '%s_IO6' % pm, '%s_IO7' % pm, '%s_IO8' % pm, 'GND', '+3V3']
        for k in range(6):
            nets[str(2 * k + 1)] = top[k]
            nets[str(2 * k + 2)] = bot[k]
        s.add('Connector_Generic:Conn_02x06_Odd_Even', nets, value=pm,
              fp='Connector_PinSocket_2.54mm:PinSocket_2x06_P2.54mm_Vertical', prefix='J')
        decap(s, '+3V3', ['10uF'])
    # osc_ctrl panel ffc: fused 3v3 out, mux outputs divided 24k/10k into xadc vaux7 / vaux12 (0-3.3 v to
    # 0-0.97 v), 1 nf across the bottom resistor for the sample-and-hold. explicit refs so nothing renumbers
    s.note('J26 OSC_CTRL FFC: both panel muxes on one 4-bit address (OSC_SEL0-3, bank 35), OSC_MUXA 24k/10k into XADC VAUX7 (K2/J2), OSC_MUXB into VAUX12 (C2/B2)')
    s.add('Connector_Generic_MountingPin:Conn_01x20_MountingPin', osc_pins(), value='PANEL FFC',
          fp='Connector_FFC-FPC:Hirose_FH12-20S-0.5SH_1x20-1MP_P0.50mm_Horizontal', ref='J26')
    s.add('Device:Polyfuse_Small', {'1': '+3V3', '2': '+3V3_OSC'}, value='0.5A hold 0603',
          fp='Fuse:Fuse_0603_1608Metric', ref='F4')
    for k, (raw, ad) in enumerate((('OSC_MUXA', 'OSC_MUXA_AD'), ('OSC_MUXB', 'OSC_MUXB_AD'))):
        R(s, raw, ad, '24k 1%', ref='R%d' % (155 + 2 * k))
        R(s, ad, 'GND', '10k 1%', ref='R%d' % (156 + 2 * k))
        C(s, ad, 'GND', '1nF C0G', ref='C%d' % (311 + k))
    return s


def build_gtp(d):
    s = d.sheet('FPGA_GTP', 'GTP quad 216, SFP cages, reference clocks', width=560)
    s.note('Lane 0 -> SFP0, lane 1 -> SFP1. REFCLK0 125 MHz LVDS XO. TX AC caps on board')
    s.note('Lanes 2/3 and REFCLK1 unused (UG482 table 5-6): RX P/N to GND, TX P/N and REFCLK1 P/N not connected')
    s.add(LIBID, PLAN, value='XC7A100T-2FGG484I', fp='Package_BGA:Xilinx_FGG484', ref='U100', units=[4, 5])
    R(s, 'GTP_RREF', '+1V2_MGT', '100 1%')
    s.pwr_flag('GTP_RREF', 355.6, 12.7)
    # ug482 table 5-7: 4.7u at bga edge + 2x0.1u on bottom side per supply
    decap(s, '+1V0_MGT', ['4.7uF', '100nF', '100nF'])
    decap(s, '+1V2_MGT', ['4.7uF', '100nF', '100nF'])

    def ac(a, b):
        C(s, a, b, '100nF', fp=C0201)

    for k in (0, 1):
        ac('GTP%d_TX_P' % k, 'SFP%d_TD_P' % k)
        ac('GTP%d_TX_N' % k, 'SFP%d_TD_N' % k)
        ac('SFP%d_RD_P' % k, 'GTP%d_RX_P' % k)
        ac('SFP%d_RD_N' % k, 'GTP%d_RX_N' % k)
    # lane 2/3 tx coupling caps dropped with the vita site, references reserved
    reserve(s, C=4)
    s.add('Oscillator:SiT9365xx-xBx-xxE', {'OE': '+3V3', 'GND': 'GND', 'OUT+': '.REFCLK0_OSC_P',
                                           'OUT-': '.REFCLK0_OSC_N', 'VDD': '+3V3'},
          value='125MHz LVDS', prefix='X')
    C(s, '+3V3', 'GND', '100nF')
    ac('.REFCLK0_OSC_P', 'GTP_REFCLK0_P')
    ac('.REFCLK0_OSC_N', 'GTP_REFCLK0_N')
    reserve(s, C=2)
    for k in (0, 1):
        v = '+3V3_SFP%d' % k
        FB(s, '+3V3', v)
        decap(s, v, ['22uF', '100nF'])
        s.add('Interface_Optical:SFP',
              {'VeeT': 'GND', 'VeeR': 'GND', 'VccT': v, 'VccR': v, 'TX_FAULT': 'SFP%d_TX_FAULT' % k,
               'TX_DISABLE': 'SFP%d_TX_DIS' % k, 'MOD_DEF2': 'SFP%d_SDA' % k, 'MOD_DEF1': 'SFP%d_SCL' % k,
               'MOD_DEF0': 'SFP%d_MOD_ABS' % k, 'RATE_SELECT': '.SFP%d_RS' % k, 'RX_LOS': 'SFP%d_LOS' % k,
               'RD-': 'SFP%d_RD_N' % k, 'RD+': 'SFP%d_RD_P' % k, 'TD+': 'SFP%d_TD_P' % k,
               'TD-': 'SFP%d_TD_N' % k, 'CAGE': 'GND'},
              value='SFP cage', fp='Connector:Connector_SFP_and_Cage', prefix='J')
        for sig in ('TX_FAULT', 'SDA', 'SCL', 'MOD_ABS', 'LOS'):
            R(s, 'SFP%d_%s' % (k, sig), '+3V3', '4.7k')
        R(s, 'SFP%d_TX_DIS' % k, '+3V3', '10k')
        R(s, '.SFP%d_RS' % k, 'GND', '10k')
        s.pwr_flag(v, 330.2 + 12.7 * k, 12.7)
    return s
