from dcommon import C, FB, R, decap, header, reserve, XTAL3225, C0402, FB0603

USBC = 'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12'
USBA = 'Connector_USB:USB_A_Molex_67643_Horizontal'


def build(d):
    s = d.sheet('MCU_IO', 'STM32 peripherals: USB HS (ULPI), USB host, Ethernet, QSPI flash, CAN', width=560)
    s.note('USB-C device port -> USB3300 ULPI PHY (480 Mbps) for DFU / mass storage / UAC2 / bulk updates')
    s.note('USB-A host on OTG_FS for USB-MIDI controllers. KSZ8863RLL 3-port switch (RJ45 + backplane), drives 50 MHz REF_CLK')
    s.note('MX66L2G45GXRI00 (24-ball BGA, top side south of the STM32) on QUADSPI bank 1 (4-bit, 256 MB mapped)')

    # usb hs phy
    s.add('Interface_USB:USB3300-EZK',
          {'1': 'GND', '2': 'GND', '33': 'GND', 'EXTVBUS': 'GND', 'NXT': 'ULPI_NXT', 'DIR': 'ULPI_DIR',
           'STP': 'ULPI_STP', 'CLKOUT': 'ULPI_CK', 'VDD1.8': '.ULPI_1V8', 'VDD3.3': '+3V3',
           'DATA7': 'ULPI_D7', 'DATA6': 'ULPI_D6', 'DATA5': 'ULPI_D5', 'DATA4': 'ULPI_D4',
           'DATA3': 'ULPI_D3', 'DATA2': 'ULPI_D2', 'DATA1': 'ULPI_D1', 'DATA0': 'ULPI_D0',
           'XO': '.ULPI_XO', 'XI': '.ULPI_XI', 'VDDA1.8': '.ULPI_1V8A', 'CPEN': 'NC', 'REG_EN': '+3V3',
           'RBIAS': '.ULPI_RBIAS', 'VBUS': 'VBUS_HS', 'ID': 'NC', 'DP': 'USBHS_DP', 'DM': 'USBHS_DM',
           'RESET': 'ULPI_RST'}, value='USB3300-EZK')
    R(s, 'ULPI_RST', 'GND', '10k')
    R(s, '.ULPI_RBIAS', 'GND', '12k 1%')
    s.add('Device:Crystal_GND24', {'1': '.ULPI_XI', '3': '.ULPI_XO', '2': 'GND', '4': 'GND'},
          value='24MHz 12pF', fp=XTAL3225, prefix='Y')
    C(s, '.ULPI_XI', 'GND', '18pF')
    C(s, '.ULPI_XO', 'GND', '18pF')
    decap(s, '+3V3', ['100nF'] * 4 + ['4.7uF'])
    decap(s, '.ULPI_1V8', ['100nF', '100nF', '4.7uF'])
    decap(s, '.ULPI_1V8A', ['100nF', '1uF'])
    s.add('Connector:USB_C_Receptacle_USB2.0_16P',
          {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'A4': 'VBUS_HS', 'A9': 'VBUS_HS',
           'B4': 'VBUS_HS', 'B9': 'VBUS_HS', 'A5': '.CC1', 'B5': '.CC2', 'A6': 'USBHS_DP', 'B6': 'USBHS_DP',
           'A7': 'USBHS_DM', 'B7': 'USBHS_DM', 'A8': 'NC', 'B8': 'NC', 'SH': 'GND'},
          value='USB-C HS', fp=USBC, prefix='J')
    R(s, '.CC1', 'GND', '5.1k')
    R(s, '.CC2', 'GND', '5.1k')
    s.add('Power_Protection:USBLC6-2SC6', {'1': 'USBHS_DP', '6': 'USBHS_DP', '3': 'USBHS_DM', '4': 'USBHS_DM',
                                            '2': 'GND', '5': 'VBUS_HS'}, value='USBLC6-2SC6')
    C(s, 'VBUS_HS', 'GND', '1uF')

    # usb fs host
    s.add('Power_Management:TPS2051CDBV', {'OUT': '+5V_USBH', 'GND': 'GND', '~{FLT}': 'USBH_OC_N',
                                            'EN': 'USBH_VBUS_EN', 'IN': '+5V'}, value='TPS2051C')
    R(s, 'USBH_OC_N', '+3V3', '10k')
    R(s, 'USBH_VBUS_EN', 'GND', '100k')
    C(s, '+5V', 'GND', '1uF')
    s.add('Device:C_Polarized_Small', {'1': '+5V_USBH', '2': 'GND'}, value='100uF 10V',
          fp='Capacitor_SMD:CP_Elec_6.3x7.7', prefix='C')
    s.add('Connector:USB_A', {'VBUS': '+5V_USBH', 'D-': 'USBH_DM', 'D+': 'USBH_DP', 'GND': 'GND', 'SH': 'GND'},
          value='USB-A HOST MIDI', fp=USBA, prefix='J')
    s.add('Power_Protection:USBLC6-2SC6', {'1': 'USBH_DP', '6': 'USBH_DP', '3': 'USBH_DM', '4': 'USBH_DM',
                                            '2': 'GND', '5': '+5V_USBH'}, value='USBLC6-2SC6')

    # ethernet
    # 3-port switch in place of the single phy: port 1 to the rj45, port 2 to the backplane switch through a
    # transformer, port 3 rmii to the stm32. default straps: unmanaged, miim on mdc/mdio, 25 MHz crystal,
    # refclko out to the mac and looped back to refclki
    s.add('MCB:KSZ8863RLL',
          {'5': 'ETH_AVDD', '22': '+3V3', '40': '+3V3', '42': 'ETH_VDDCR', '32': 'ETH_VDDCR', '7': '.ETH_A1V8',
           '10': 'GND', '21': 'GND', '31': 'GND', '41': 'GND',
           '16': 'ETH_TX_EN', '20': 'ETH_TXD0', '19': 'ETH_TXD1', '18': 'NC', '17': 'NC', '24': 'NC',
           '25': 'ETH_CRS_DV', '29': 'ETH_RXD0', '28': 'ETH_RXD1', '27': 'NC',
           '26': 'ETH_REF_CLK', '23': 'ETH_REF_CLK', '30': 'NC', '33': 'NC', '34': 'NC',
           '36': 'ETH_MDC', '37': 'ETH_MDIO', '38': 'NC', '39': '.ETH_SPISN', '35': 'NC', '47': 'ETH_NRST',
           '14': '.ETH_XI', '15': '.ETH_XO',
           '4': '.ETH_TXP', '3': '.ETH_TXN', '2': '.ETH_RXP', '1': '.ETH_RXN',
           '12': '.ETH2_TXP', '11': '.ETH2_TXN', '9': '.ETH2_RXP', '8': '.ETH2_RXN',
           '6': '.ETH_ISET', '48': '.ETH_FXSD', '44': '.ETH_P1AN', '43': 'NC', '46': 'NC', '45': 'NC'},
          value='KSZ8863RLL', by='num')
    R(s, '.ETH_ISET', 'GND', '11.8k 1%')
    R(s, '.ETH_SPISN', '+3V3', '4.7k')
    R(s, '.ETH_P1AN', '+3V3', '4.7k')     # strap: auto-negotiation on for port 1
    R(s, 'ETH_NRST', '+3V3', '10k')
    R(s, 'ETH_MDIO', '+3V3', '1.5k')
    R(s, '.ETH_FXSD', 'GND', '1k')
    s.add('Device:Crystal_GND24', {'1': '.ETH_XI', '3': '.ETH_XO', '2': 'GND', '4': 'GND'},
          value='25MHz 10pF', fp=XTAL3225, prefix='Y')
    C(s, '.ETH_XI', 'GND', '15pF')
    C(s, '.ETH_XO', 'GND', '15pF')
    # eth_vddcr is the 1.8 V core rail from the chip's own regulator (vddco)
    decap(s, 'ETH_VDDCR', ['1uF', '100nF'])
    FB(s, '+3V3', 'ETH_AVDD')
    decap(s, 'ETH_AVDD', ['10uF', '100nF', '100nF'])
    decap(s, '+3V3', ['100nF'])
    # termination and centre-tap feed are footprints only (not fitted): the datasheet does not say whether
    # the pairs are terminated and biased on chip, check the microchip hardware checklist before fitting
    for n in ('.ETH_TXP', '.ETH_TXN', '.ETH_RXP', '.ETH_RXN'):
        R(s, n, 'ETH_AVDD', '49.9 1%', dnp=True)
    s.add('Connector:RJ45_Hanrun_HR911105A_Horizontal',
          {'1': '.ETH_TXP', '2': '.ETH_TXN', '3': '.ETH_RXP', '6': '.ETH_RXN', '4': '.ETH_CT', '5': '.ETH_CT_RX',
           '8': 'GND', '9': 'NC', '10': 'NC', '11': 'NC', '12': 'NC', 'SH': 'GND'},
          value='HR911105A', prefix='J')
    # centre-tap feeds at the jack come from +3V3: the analog rail now lives at the chip, across the board
    R(s, '.ETH_CT', '+3V3', '0', dnp=True)
    C(s, '.ETH_CT', 'GND', '100nF')
    # parts added with the switch keep fixed references so nothing else is renumbered
    C(s, '+3V3', 'GND', '100nF', ref='C313')
    s.add('Device:FerriteBead_Small', {'1': 'ETH_VDDCR', '2': '.ETH_A1V8'}, value='600R@100MHz', fp=FB0603, ref='FB9')
    C(s, '.ETH_A1V8', 'GND', '100nF', ref='C314')
    C(s, '.ETH_A1V8', 'GND', '1uF', ref='C315')
    C(s, 'ETH_VDDCR', 'GND', '10uF', ref='C316')
    C(s, '.ETH_CT_RX', 'GND', '100nF', ref='C317')
    R(s, '.ETH_CT_RX', '+3V3', '0', ref='R159', dnp=True)
    # port 2 to the backplane switch (slot 0 first port): card transmits on a7/c7, receives on a9/c9
    s.add('Transformer:TG110-S050N2xx',
          {'14': '.ETH2_TXP', '16': '.ETH2_TXN', '15': '.ETH2_CT_TX', '9': '.ETH2_RXP', '11': '.ETH2_RXN',
           '10': '.ETH2_CT_RX', '3': 'BP_ETH_TXP', '1': 'BP_ETH_TXN', '2': '.BP_ETH_CT_TX',
           '8': 'BP_ETH_RXP', '6': 'BP_ETH_RXN', '7': '.BP_ETH_CT_RX'},
          value='TG110-S050N2', by='num', ref='TR1')
    C(s, '.ETH2_CT_TX', 'GND', '100nF', ref='C318')
    C(s, '.ETH2_CT_RX', 'GND', '100nF', ref='C319')
    R(s, '.ETH2_CT_TX', 'ETH_AVDD', '0', ref='R160', dnp=True)
    R(s, '.ETH2_CT_RX', 'ETH_AVDD', '0', ref='R161', dnp=True)
    for k, n in enumerate(('.ETH2_TXP', '.ETH2_TXN', '.ETH2_RXP', '.ETH2_RXN')):
        R(s, n, 'ETH_AVDD', '49.9 1%', ref='R%d' % (162 + k), dnp=True)
    C(s, '.BP_ETH_CT_TX', 'GND', '100nF', ref='C320')
    C(s, '.BP_ETH_CT_RX', 'GND', '100nF', ref='C321')

    # quadspi flashes
    # the bank 2 flash (U19) and its two caps were dropped on 2026-12-29: its nets could not be laid without crossing bank 1
    for bk, cs in (('BK1', 'QSPI_NCS'),):
        s.add('MCB:QSPI_NOR_BGA24',
              {'~{CS}': cs, 'CLK': 'QSPI_CLK', 'DI/IO0': 'QSPI_%s_IO0' % bk, 'DO/IO1': 'QSPI_%s_IO1' % bk,
               '~{WP}/IO2': 'QSPI_%s_IO2' % bk, 'IO3': 'QSPI_%s_IO3' % bk, 'VCC': '+3V3', 'GND': 'GND'},
              value='MX66L2G45GXRI00', props={'LCSC': 'C2802777'})
        decap(s, '+3V3', ['100nF', '1uF'])
    reserve(s, U=1, C=2)
    R(s, 'QSPI_NCS', '+3V3', '10k')

    # can-fd transceiver to backplane
    s.add('Interface_CAN_LIN:SN65HVD230', {'D': 'FDCAN1_TX', 'GND': 'GND', 'VCC': '+3V3', 'R': 'FDCAN1_RX',
                                            'Vref': 'NC', 'CANL': 'BP_CANL', 'CANH': 'BP_CANH', 'Rs': 'GND'},
          value='SN65HVD230')
    C(s, '+3V3', 'GND', '100nF')
    s.add('Jumper:SolderJumper_2_Open', {'A': 'BP_CANH', 'B': '.CAN_TERM'}, value='CAN_TERM',
          fp='Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm', prefix='JP')
    R(s, '.CAN_TERM', 'BP_CANL', '120')
    # the 3-pin can header sat in the mezzanine card's way: two small test points instead. its J number
    # stays reserved so no other connector is renumbered
    s.d.ref('J')
    for n, r in (('BP_CANH', 'TP31'), ('BP_CANL', 'TP32')):
        s.add('Connector:TestPoint', {'1': n}, value='TP ' + n[3:], fp='TestPoint:TestPoint_Pad_D1.0mm', ref=r)
    for i, n in enumerate(('VBUS_HS', 'ETH_VDDCR', 'ETH_AVDD')):
        s.pwr_flag(n, 330.2 + 12.7 * i, 12.7)
    return s
