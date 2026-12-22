# pin plans

Generated from the same tables that build the schematic, so these match the design.

## STM32H755XIH6 (TFBGA265)

FMC bank 1 runs as a synchronous NOR/PSRAM bus, 32-bit, non-multiplexed, with
A0-A18 (2 MB window). NL/NADV is not used: the FPGA latches the address on the
first FMC_CLK edge with NE1 low, and the address is held for the whole burst
(DS12919 fig 32/33). FMC_CLK max is 125 MHz at 3.3 V.

| pin | net | function |
|---|---|---|
| PA1 | ETH_REF_CLK | ETH_REF_CLK |
| PA2 | ETH_MDIO | ETH_MDIO |
| PA3 | ULPI_D0 | USB_OTG_HS_ULPI_D0 |
| PA4 | STM32_DAC1_OUT1 | DAC1_OUT1 |
| PA5 | ULPI_CK | USB_OTG_HS_ULPI_CK |
| PA7 | ETH_CRS_DV | ETH_CRS_DV |
| PA11 | USBH_DM | USB_OTG_FS_DM |
| PA12 | USBH_DP | USB_OTG_FS_DP |
| PA13 | SWDIO | DEBUG_JTMS-SWDIO |
| PA14 | SWCLK | DEBUG_JTCK-SWCLK |
| PB0 | ULPI_D1 | USB_OTG_HS_ULPI_D1 |
| PB1 | ULPI_D2 | USB_OTG_HS_ULPI_D2 |
| PB3 | SWO | DEBUG_JTDO-SWO |
| PB5 | ULPI_D7 | USB_OTG_HS_ULPI_D7 |
| PB6 | I2C1_SCL | I2C1_SCL |
| PB7 | I2C1_SDA | I2C1_SDA |
| PB8 | FDCAN1_RX | FDCAN1_RX |
| PB9 | FDCAN1_TX | FDCAN1_TX |
| PB10 | ULPI_D3 | USB_OTG_HS_ULPI_D3 |
| PB11 | ULPI_D4 | USB_OTG_HS_ULPI_D4 |
| PB12 | ULPI_D5 | USB_OTG_HS_ULPI_D5 |
| PB13 | ULPI_D6 | USB_OTG_HS_ULPI_D6 |
| PB14 | CONSOLE_TX | USART1_TX |
| PB15 | CONSOLE_RX | USART1_RX |
| PC0 | ULPI_STP | USB_OTG_HS_ULPI_STP |
| PC1 | ETH_MDC | ETH_MDC |
| PC4 | ETH_RXD0 | ETH_RXD0 |
| PC5 | ETH_RXD1 | ETH_RXD1 |
| PC10 | MCU_PC10 | GPIO |
| PC11 | MCU_PC11 | GPIO |
| PC12 | MCU_PC12 | GPIO |
| PC14 | LSE_IN | RCC_OSC32_IN |
| PC15 | LSE_OUT | RCC_OSC32_OUT |
| PD0 | FMC_D2 | FMC_D2 |
| PD1 | FMC_D3 | FMC_D3 |
| PD3 | FMC_CLK | FMC_CLK |
| PD4 | FMC_NOE | FMC_NOE |
| PD5 | FMC_NWE | FMC_NWE |
| PD6 | FMC_NWAIT | FMC_NWAIT |
| PD7 | FMC_NE1 | FMC_NE1 |
| PD8 | FMC_D13 | FMC_D13 |
| PD9 | FMC_D14 | FMC_D14 |
| PD10 | FMC_D15 | FMC_D15 |
| PD11 | FMC_A16 | FMC_A16 |
| PD12 | FMC_A17 | FMC_A17 |
| PD13 | FMC_A18 | FMC_A18 |
| PD14 | FMC_D0 | FMC_D0 |
| PD15 | FMC_D1 | FMC_D1 |
| PE0 | FMC_NBL0 | FMC_NBL0 |
| PE1 | FMC_NBL1 | FMC_NBL1 |
| PE2 | MCU_PE2 | GPIO |
| PE5 | MCU_PE5 | GPIO |
| PE6 | MCU_PE6 | GPIO |
| PE7 | FMC_D4 | FMC_D4 |
| PE8 | FMC_D5 | FMC_D5 |
| PE9 | FMC_D6 | FMC_D6 |
| PE10 | FMC_D7 | FMC_D7 |
| PE11 | FMC_D8 | FMC_D8 |
| PE12 | FMC_D9 | FMC_D9 |
| PE13 | FMC_D10 | FMC_D10 |
| PE14 | FMC_D11 | FMC_D11 |
| PE15 | FMC_D12 | FMC_D12 |
| PF0 | FMC_A0 | FMC_A0 |
| PF1 | FMC_A1 | FMC_A1 |
| PF2 | FMC_A2 | FMC_A2 |
| PF3 | FMC_A3 | FMC_A3 |
| PF4 | FMC_A4 | FMC_A4 |
| PF5 | FMC_A5 | FMC_A5 |
| PF6 | QSPI_BK1_IO3 | QUADSPI_BK1_IO3 |
| PF7 | QSPI_BK1_IO2 | QUADSPI_BK1_IO2 |
| PF8 | QSPI_BK1_IO0 | QUADSPI_BK1_IO0 |
| PF9 | QSPI_BK1_IO1 | QUADSPI_BK1_IO1 |
| PF10 | QSPI_CLK | QUADSPI_CLK |
| PF12 | FMC_A6 | FMC_A6 |
| PF13 | FMC_A7 | FMC_A7 |
| PF14 | FMC_A8 | FMC_A8 |
| PF15 | FMC_A9 | FMC_A9 |
| PG0 | FMC_A10 | FMC_A10 |
| PG1 | FMC_A11 | FMC_A11 |
| PG2 | FMC_A12 | FMC_A12 |
| PG3 | FMC_A13 | FMC_A13 |
| PG4 | FMC_A14 | FMC_A14 |
| PG5 | FMC_A15 | FMC_A15 |
| PG6 | QSPI_NCS | QUADSPI_BK1_NCS |
| PG7 | FPGA_IRQ0 | GPIO |
| PG8 | FPGA_IRQ1 | GPIO |
| PG9 | QSPI_BK2_IO2 | QUADSPI_BK2_IO2 |
| PG10 | BP_ALERT_N | GPIO |
| PG11 | ETH_TX_EN | ETH_TX_EN |
| PG12 | ETH_TXD1 | ETH_TXD1 |
| PG13 | ETH_TXD0 | ETH_TXD0 |
| PG14 | QSPI_BK2_IO3 | QUADSPI_BK2_IO3 |
| PH0 | HSE_IN | RCC_OSC_IN |
| PH1 | HSE_OUT | RCC_OSC_OUT |
| PH2 | QSPI_BK2_IO0 | QUADSPI_BK2_IO0 |
| PH3 | QSPI_BK2_IO1 | QUADSPI_BK2_IO1 |
| PH4 | ULPI_NXT | USB_OTG_HS_ULPI_NXT |
| PH5 | FPGA_RST_N | GPIO |
| PH6 | FPGA_CSI_B | GPIO |
| PH7 | FPGA_RDWR_B | GPIO |
| PH8 | FMC_D16 | FMC_D16 |
| PH9 | FMC_D17 | FMC_D17 |
| PH10 | FMC_D18 | FMC_D18 |
| PH11 | FMC_D19 | FMC_D19 |
| PH12 | FMC_D20 | FMC_D20 |
| PH13 | FMC_D21 | FMC_D21 |
| PH14 | FMC_D22 | FMC_D22 |
| PH15 | FMC_D23 | FMC_D23 |
| PI0 | FMC_D24 | FMC_D24 |
| PI1 | FMC_D25 | FMC_D25 |
| PI2 | FMC_D26 | FMC_D26 |
| PI3 | FMC_D27 | FMC_D27 |
| PI4 | FMC_NBL2 | FMC_NBL2 |
| PI5 | FMC_NBL3 | FMC_NBL3 |
| PI6 | FMC_D28 | FMC_D28 |
| PI7 | FMC_D29 | FMC_D29 |
| PI8 | FPGA_CCLK | GPIO |
| PI9 | FMC_D30 | FMC_D30 |
| PI10 | FMC_D31 | FMC_D31 |
| PI11 | ULPI_DIR | USB_OTG_HS_ULPI_DIR |
| PI15 | MCU_LED0 | GPIO |
| PJ4 | FPGA_DONE | GPIO |
| PJ7 | FPGA_PROGRAM_B | GPIO |
| PJ8 | MCU_UART_TX | UART8_TX |
| PJ9 | MCU_UART_RX | UART8_RX |
| PJ10 | FPGA_INIT_B | GPIO |
| PJ11 | MCU_LED1 | GPIO |
| PK2 | IOX_INT_N | GPIO |
| PK5 | BP_RESET_N | GPIO |

Slow controls live on the TCA9535 at I2C1 address 0x20: P07 PG_1V8, P10 ETH_NRST,
P11 ULPI_RST, P12 USBH_VBUS_EN, P13 USBH_OC_N, P14-P17 spare (IOX_SPARE header, slot
address on P14-P16). P00-P06 are unused (they were VADJ and VITA sideband): set them
as outputs in firmware, the TCA9535 has no internal pull-ups.

## XC7A100T-2FGG484 banks

- bank 14: FMC D0-D31 sit on the SelectMAP D00-D31 pins, so the same wires carry
  the bitstream at boot. CSI_B and RDWR_B are STM32 GPIOs.
- bank 34: DDR3L. Data bytes in T0/T1, address/command in T2/T3 with CK in T3 and
  ODT on IO_0, RESET_N on IO_25. CS_N is tied low at the DRAM. This follows the
  UG586 byte-group rules (same layout as the Arty A7-100).
- bank 16 (3.3 V): FFC fast port (7 data pairs, FFC_CLK on the L12 MRCC pair, 8 single-ended), OSC_SEL0 (D15)
  and Pmod C. Bank 35 (3.3 V): SFP sideband, LEDs, AUD_CLK_44K and the OSC_CTRL panel (mux
  address OSC_SEL1-3, XADC VAUX7/VAUX12). At VCCO 3.3 V the pairs take LVDS_25 inputs only
  (no internal DIFF_TERM, terminate at the receiver); outputs are TMDS_33 or LVCMOS33.

### bank 13 (VCCO 3.3 V)

| ball | pin | net |
|---|---|---|
| AA10 | L9P_T1_DQS | AUD_DAC_LRCK |
| AA9 | L8P_T1 | AUD_DAC_MCLK |
| AA11 | L9N_T1_DQS | AUD_DAC_SCLK |
| W10 | L10N_T1 | AUD_DAC_SDIN |
| Y17 | 0 | PMODA_IO1 |
| AA16 | L1N_T0 | PMODA_IO2 |
| Y16 | L1P_T0 | PMODA_IO3 |
| AB17 | L2N_T0 | PMODA_IO4 |
| AB16 | L2P_T0 | PMODA_IO5 |
| AB13 | L3N_T0_DQS | PMODA_IO6 |
| AA13 | L3P_T0_DQS | PMODA_IO7 |
| AB15 | L4N_T0 | PMODA_IO8 |
| AA15 | L4P_T0 | PMODB_IO1 |
| AA14 | L5N_T0 | PMODB_IO2 |
| Y13 | L5P_T0 | PMODB_IO3 |
| Y14 | L6N_T0_VREF | PMODB_IO4 |
| W14 | L6P_T0 | PMODB_IO5 |
| AB12 | L7N_T1 | PMODB_IO6 |
| AB11 | L7P_T1 | PMODB_IO7 |
| AB10 | L8N_T1 | PMODB_IO8 |
| Y12 | L11N_T1_SRCC | SFP0_LOS |
| V10 | L10P_T1 | SFP0_MOD_ABS |
| Y11 | L11P_T1_SRCC | SFP0_TX_FAULT |
| V13 | L13P_T2_MRCC | SFP1_MOD_ABS |
| T14 | L15P_T2_DQS | SFP1_SCL |

### bank 14 (VCCO 3.3 V)

| ball | pin | net |
|---|---|---|
| W19 | L12P_T1_MRCC | FMC_CLK |
| P22 | L1P_T0_D00_MOSI | FMC_D0 |
| R22 | L1N_T0_D01_DIN | FMC_D1 |
| W22 | L7N_T1_D10 | FMC_D10 |
| AA20 | L8P_T1_D11 | FMC_D11 |
| AA21 | L8N_T1_D12 | FMC_D12 |
| Y22 | L9N_T1_DQS_D13 | FMC_D13 |
| AB21 | L10P_T1_D14 | FMC_D14 |
| AB22 | L10N_T1_D15 | FMC_D15 |
| P15 | L22P_T3_A05_D21 | FMC_D16 |
| P14 | L19P_T3_A10_D26 | FMC_D17 |
| R18 | L20P_T3_A08_D24 | FMC_D18 |
| R17 | L24N_T3_A00_D16 | FMC_D19 |
| P21 | L2P_T0_D02 | FMC_D2 |
| R16 | L22N_T3_A04_D20 | FMC_D20 |
| T18 | L20N_T3_A07_D23 | FMC_D21 |
| R14 | L19N_T3_A09_D25_VREF | FMC_D22 |
| W17 | L16N_T2_A15_D31 | FMC_D23 |
| AB18 | L17N_T2_A13_D29 | FMC_D24 |
| AA18 | L17P_T2_A14_D30 | FMC_D25 |
| U17 | L18P_T2_A12_D28 | FMC_D26 |
| U18 | L18N_T2_A11_D27 | FMC_D27 |
| N13 | L23P_T3_A03_D19 | FMC_D28 |
| N14 | L23N_T3_A02_D18 | FMC_D29 |
| R21 | L2N_T0_D03 | FMC_D3 |
| P16 | L24P_T3_A01_D17 | FMC_D30 |
| P17 | L21N_T3_DQS_A06_D22 | FMC_D31 |
| T21 | L4P_T0_D04 | FMC_D4 |
| U21 | L4N_T0_D05 | FMC_D5 |
| P19 | L5P_T0_D06 | FMC_D6 |
| R19 | L5N_T0_D07 | FMC_D7 |
| T20 | L6N_T0_D08_VREF | FMC_D8 |
| W21 | L7P_T1_D09 | FMC_D9 |
| T19 | L6P_T0_FCS_B | FMC_NBL0 |
| P20 | 0 | FMC_NBL1 |
| N15 | 25 | FMC_NBL2 |
| N17 | L21P_T3_DQS | FMC_NBL3 |
| V22 | L3N_T0_DQS_EMCCLK | FMC_NE1 |
| V20 | L11N_T1_SRCC | FMC_NOE |
| U20 | L11P_T1_SRCC | FMC_NWAIT |
| Y21 | L9P_T1_DQS | FMC_NWE |
| V17 | L16P_T2_CSI_B | FPGA_CSI_B |
| AB20 | L15N_T2_DQS_DOUT_CSO_B | FPGA_IRQ0 |
| V19 | L14N_T2_SRCC | FPGA_IRQ1 |
| U22 | L3P_T0_DQS_PUDC_B | FPGA_PUDC_B |
| AA19 | L15P_T2_DQS_RDWR_B | FPGA_RDWR_B |
| W20 | L12N_T1_MRCC | FPGA_RST_N |
| Y19 | L13N_T2_MRCC | MCU_UART_RX |
| Y18 | L13P_T2_MRCC | MCU_UART_TX |

### bank 15 (VCCO 3.3 V)

| ball | pin | net |
|---|---|---|
| K18 | L13P_T2_MRCC | AUD_CLK_48K |
| K14 | L19N_T3_A21_VREF | BP_LINK0 |
| K13 | L19P_T3_A22 | BP_LINK1 |
| L13 | L20N_T3_A19 | BP_LINK2 |
| M21 | L10P_T1_AD11P | BP_RS485_DE |
| N22 | L15P_T2_DQS | BP_RS485_RX |
| M22 | L15N_T2_DQS_ADV_B | BP_RS485_TX |
| N20 | L18P_T2_A24 | BP_SYNC |
| L19 | L14P_T2_SRCC | BP_SYNC_CLK |
| G20 | L8N_T1_AD10N | FMC_A0 |
| G18 | L4N_T0 | FMC_A1 |
| H17 | L6P_T0 | FMC_A10 |
| G15 | L2P_T0_AD8P | FMC_A11 |
| H14 | L3N_T0_DQS_AD1N | FMC_A12 |
| H13 | L1P_T0_AD0P | FMC_A13 |
| J15 | L5P_T0_AD9P | FMC_A14 |
| J14 | L3P_T0_DQS_AD1P | FMC_A15 |
| H15 | L5N_T0_AD9N | FMC_A16 |
| G13 | L1N_T0_AD0N | FMC_A17 |
| J16 | 0 | FMC_A18 |
| G17 | L4P_T0 | FMC_A2 |
| H22 | L7N_T1_AD2N | FMC_A3 |
| J22 | L7P_T1_AD2P | FMC_A4 |
| H20 | L8P_T1_AD10P | FMC_A5 |
| G16 | L2N_T0_AD8N | FMC_A6 |
| H18 | L6N_T0_VREF | FMC_A7 |
| K22 | L9N_T1_DQS_AD3N | FMC_A8 |
| K21 | L9P_T1_DQS_AD3P | FMC_A9 |
| J19 | L12P_T1_MRCC | SYSCLK_100M |

### bank 16 (VCCO 3.3 V)

| ball | pin | net |
|---|---|---|
| C17 | L12N_T1_MRCC | FFC_CLK_N |
| D17 | L12P_T1_MRCC | FFC_CLK_P |
| G22 | L24N_T3 | FFC_D0_N |
| G21 | L24P_T3 | FFC_D0_P |
| F20 | L18N_T2 | FFC_D1_N |
| F19 | L18P_T2 | FFC_D1_P |
| D19 | L14N_T2_SRCC | FFC_D2_N |
| E19 | L14P_T2_SRCC | FFC_D2_P |
| D21 | L23N_T3 | FFC_D3_N |
| E21 | L23P_T3 | FFC_D3_P |
| D22 | L22N_T3 | FFC_D4_N |
| E22 | L22P_T3 | FFC_D4_P |
| C20 | L19N_T3_VREF | FFC_D5_N |
| D20 | L19P_T3 | FFC_D5_P |
| B22 | L20N_T3 | FFC_D6_N |
| C22 | L20P_T3 | FFC_D6_P |
| A21 | L21N_T3_DQS | FFC_IO0 |
| A20 | L16N_T2 | FFC_IO1 |
| A19 | L17N_T2 | FFC_IO2 |
| A18 | L17P_T2 | FFC_IO3 |
| A16 | L9N_T1_DQS | FFC_IO4 |
| A15 | L9P_T1_DQS | FFC_IO5 |
| A14 | L10N_T1 | FFC_IO6 |
| A13 | L10P_T1 | FFC_IO7 |
| D15 | L6N_T0_VREF | OSC_SEL0 |
| B21 | L21P_T3_DQS | PMOD_IO0_F |
| B20 | L16P_T2 | PMOD_IO1_F |
| B18 | L11N_T1_SRCC | PMOD_IO2_F |
| B17 | L11P_T1_SRCC | PMOD_IO3_F |
| C19 | L13N_T2_MRCC | PMOD_IO4_F |
| C18 | L13P_T2_MRCC | PMOD_IO5_F |
| F21 | 25 | PMOD_IO6_F |
| E18 | L15N_T2_DQS | PMOD_IO7_F |
| B15 | L7P_T1 | SC_NRST |
| C13 | L8P_T1 | SC_SWCLK |
| B13 | L8N_T1 | SC_SWDIO |
| C14 | L3P_T0_DQS | SC_SWO |
| C15 | L3N_T0_DQS | SC_UART_RX |
| B16 | L7N_T1 | SC_UART_TX |

### bank 34 (VCCO 1.35 V)

| ball | pin | net |
|---|---|---|
| Y9 | L24N_T3 | DDR_A0 |
| V5 | L16N_T2 | DDR_A1 |
| W9 | L24P_T3 | DDR_A10 |
| U5 | L14N_T2_SRCC | DDR_A11 |
| T5 | L14P_T2_SRCC | DDR_A12 |
| AB6 | L20N_T3 | DDR_A13 |
| W5 | L15N_T2_DQS | DDR_A14 |
| Y6 | L18P_T2 | DDR_A2 |
| W6 | L15P_T2_DQS | DDR_A3 |
| T6 | L17N_T2 | DDR_A4 |
| AA6 | L18N_T2 | DDR_A5 |
| R4 | L13P_T2_MRCC | DDR_A6 |
| V7 | L19P_T3 | DDR_A7 |
| U6 | L16P_T2 | DDR_A8 |
| W7 | L19N_T3_VREF | DDR_A9 |
| Y7 | L23N_T3 | DDR_BA0 |
| T4 | L13N_T2_MRCC | DDR_BA1 |
| Y8 | L23P_T3 | DDR_BA2 |
| AA8 | L22P_T3 | DDR_CAS_N |
| R6 | L17P_T2 | DDR_CKE |
| V8 | L21N_T3_DQS | DDR_CK_N |
| V9 | L21P_T3_DQS | DDR_CK_P |
| V4 | L12P_T1_MRCC | DDR_DM0 |
| U3 | L6P_T0 | DDR_DM1 |
| AB2 | L8N_T1 | DDR_DQ0 |
| AA4 | L11N_T1_SRCC | DDR_DQ1 |
| U2 | L2P_T0 | DDR_DQ10 |
| W1 | L5P_T0 | DDR_DQ11 |
| W2 | L4P_T0 | DDR_DQ12 |
| Y2 | L4N_T0 | DDR_DQ13 |
| V2 | L2N_T0 | DDR_DQ14 |
| U1 | L1N_T0 | DDR_DQ15 |
| AB3 | L8P_T1 | DDR_DQ2 |
| AB5 | L10N_T1 | DDR_DQ3 |
| AB1 | L7N_T1 | DDR_DQ4 |
| Y4 | L11P_T1_SRCC | DDR_DQ5 |
| AA1 | L7P_T1 | DDR_DQ6 |
| AA5 | L10P_T1 | DDR_DQ7 |
| T1 | L1P_T0 | DDR_DQ8 |
| Y1 | L5N_T0 | DDR_DQ9 |
| AA3 | L9N_T1_DQS | DDR_DQS0_N |
| Y3 | L9P_T1_DQS | DDR_DQS0_P |
| R2 | L3N_T0_DQS | DDR_DQS1_N |
| R3 | L3P_T0_DQS | DDR_DQS1_P |
| T3 | 0 | DDR_ODT |
| AB7 | L20P_T3 | DDR_RAS_N |
| U7 | 25 | DDR_RESET_N |
| AB8 | L22N_T3 | DDR_WE_N |

### bank 35 (VCCO 3.3 V)

| ball | pin | net |
|---|---|---|
| H3 | L11P_T1_SRCC | AUD_CLK_44K |
| E1 | L3P_T0_DQS_AD5P | FPGA_LED0 |
| F1 | L5N_T0_AD13N | FPGA_LED1 |
| G1 | L5P_T0_AD13P | FPGA_LED2 |
| G2 | L8N_T1_AD14N | FPGA_LED3 |
| B2 | L2N_T0_AD12N | GND |
| J2 | L9N_T1_DQS_AD7N | GND |
| K2 | L9P_T1_DQS_AD7P | OSC_MUXA_AD |
| C2 | L2P_T0_AD12P | OSC_MUXB_AD |
| M3 | L16P_T2 | OSC_SEL1 |
| E3 | L6N_T0_VREF | OSC_SEL2 |
| E2 | L4P_T0 | OSC_SEL3 |
| D1 | L3N_T0_DQS_AD5N | SFP0_SCL |
| B1 | L1P_T0_AD4P | SFP0_SDA |
| A1 | L1N_T0_AD4N | SFP0_TX_DIS |
| M1 | L15P_T2_DQS | SFP1_LOS |
| L1 | L15N_T2_DQS | SFP1_SDA |
| K1 | L7P_T1_AD6P | SFP1_TX_DIS |
| J1 | L7N_T1_AD6N | SFP1_TX_FAULT |

### GTP quad 216

| lane | use |
|---|---|
| 0 | SFP0 (TX/RX AC coupled on board) |
| 1 | SFP1 |
| 2, 3 | unused: RX P/N to GND, TX P/N open (UG482 table 5-6, partially used quad) |
| REFCLK0 | 125 MHz LVDS XO (SiT9120) |
| REFCLK1 | unused, pins open (UG482 table 5-6) |

## FFC fast port (J20, Hirose FH12-40S-0.5SH, 0.5 mm)

Ground-pair-ground: every pair has a GND pin on each side. Pin 40 is +5V through a
0.5 A polyfuse (F3), pins 38/39 are +3V3, the mounting pads are GND.

| pin | net | FPGA ball |
|---|---|---|
| 1 | GND | Y15 (GND) |
| 2 | FFC_D0_P | G21 (IO_L24P_T3_16) |
| 3 | FFC_D0_N | G22 (IO_L24N_T3_16) |
| 4 | GND | Y15 (GND) |
| 5 | FFC_D1_P | F19 (IO_L18P_T2_16) |
| 6 | FFC_D1_N | F20 (IO_L18N_T2_16) |
| 7 | GND | Y15 (GND) |
| 8 | FFC_D2_P | E19 (IO_L14P_T2_SRCC_16) |
| 9 | FFC_D2_N | D19 (IO_L14N_T2_SRCC_16) |
| 10 | GND | Y15 (GND) |
| 11 | FFC_D3_P | E21 (IO_L23P_T3_16) |
| 12 | FFC_D3_N | D21 (IO_L23N_T3_16) |
| 13 | GND | Y15 (GND) |
| 14 | FFC_D4_P | E22 (IO_L22P_T3_16) |
| 15 | FFC_D4_N | D22 (IO_L22N_T3_16) |
| 16 | GND | Y15 (GND) |
| 17 | FFC_D5_P | D20 (IO_L19P_T3_16) |
| 18 | FFC_D5_N | C20 (IO_L19N_T3_VREF_16) |
| 19 | GND | Y15 (GND) |
| 20 | FFC_D6_P | C22 (IO_L20P_T3_16) |
| 21 | FFC_D6_N | B22 (IO_L20N_T3_16) |
| 22 | GND | Y15 (GND) |
| 23 | FFC_CLK_P | D17 (IO_L12P_T1_MRCC_16) |
| 24 | FFC_CLK_N | C17 (IO_L12N_T1_MRCC_16) |
| 25 | GND | Y15 (GND) |
| 26 | FFC_IO0 | A21 (IO_L21N_T3_DQS_16) |
| 27 | FFC_IO1 | A20 (IO_L16N_T2_16) |
| 28 | GND | Y15 (GND) |
| 29 | FFC_IO2 | A19 (IO_L17N_T2_16) |
| 30 | FFC_IO3 | A18 (IO_L17P_T2_16) |
| 31 | GND | Y15 (GND) |
| 32 | FFC_IO4 | A16 (IO_L9N_T1_DQS_16) |
| 33 | FFC_IO5 | A15 (IO_L9P_T1_DQS_16) |
| 34 | GND | Y15 (GND) |
| 35 | FFC_IO6 | A14 (IO_L10N_T1_16) |
| 36 | FFC_IO7 | A13 (IO_L10P_T1_16) |
| 37 | GND | Y15 (GND) |
| 38 | +3V3 | T12 (VCCO_0) |
| 39 | +3V3 | T12 (VCCO_0) |
| 40 | +5V_FFC | - |
| MP | GND | Y15 (GND) |

## OSC_CTRL panel (J26, Hirose FH12-20S-0.5SH, 0.5 mm, bottom side)

Same 20-pin order as the panel's J5 (GCT FFC2B28-20-G), pin 1 to pin 1. Both muxes
share one address: SEL_A<n> (pins 2-5) and SEL_B<n> (pins 12-15) are tied to OSC_SEL<n>
on this board. Pins 9/19 are +3V3 through a 0.5 A polyfuse (F4). OSC_MUXA and OSC_MUXB go through a 24k/10k
divider (1 nF across the 10k) into XADC VAUX7 (K2, VAUXN J2 at GND) and VAUX12
(C2, VAUXN B2 at GND): 0-3.3 V reads as 0-0.971 V, unipolar mode.

| pin | net | FPGA ball |
|---|---|---|
| 1 | GND | - |
| 2 | OSC_SEL0 | D15 (IO_L6N_T0_VREF_16) |
| 3 | OSC_SEL1 | M3 (IO_L16P_T2_35) |
| 4 | OSC_SEL2 | E3 (IO_L6N_T0_VREF_35) |
| 5 | OSC_SEL3 | E2 (IO_L4P_T0_35) |
| 6 | GND | - |
| 7 | OSC_MUXA | R155/R156/C311 to K2 (IO_L9P_T1_DQS_AD7P_35) |
| 8 | GND | - |
| 9 | +3V3_OSC | - |
| 10 | GND | - |
| 11 | GND | - |
| 12 | OSC_SEL0 | D15 (IO_L6N_T0_VREF_16) |
| 13 | OSC_SEL1 | M3 (IO_L16P_T2_35) |
| 14 | OSC_SEL2 | E3 (IO_L6N_T0_VREF_35) |
| 15 | OSC_SEL3 | E2 (IO_L4P_T0_35) |
| 16 | GND | - |
| 17 | OSC_MUXB | R157/R158/C312 to C2 (IO_L2P_T0_AD12P_35) |
| 18 | GND | - |
| 19 | +3V3_OSC | - |
| 20 | GND | - |
| MP | GND | - |

## Pmod C (J25, Digilent 12-pin, SMD vertical socket)

Pins 5/11 GND, 6/12 +3V3. 33R series resistors sit between the FPGA and the socket.

| Pmod pin | net | series R | FPGA ball |
|---|---|---|---|
| 1 | PMOD_IO0 | R147 33R | B21 (IO_L21P_T3_DQS_16) |
| 2 | PMOD_IO1 | R148 33R | B20 (IO_L16P_T2_16) |
| 3 | PMOD_IO2 | R149 33R | B18 (IO_L11N_T1_SRCC_16) |
| 4 | PMOD_IO3 | R150 33R | B17 (IO_L11P_T1_SRCC_16) |
| 7 | PMOD_IO4 | R151 33R | C19 (IO_L13N_T2_MRCC_16) |
| 8 | PMOD_IO5 | R152 33R | C18 (IO_L13P_T2_MRCC_16) |
| 9 | PMOD_IO6 | R153 33R | F21 (IO_25_16) |
| 10 | PMOD_IO7 | R154 33R | E18 (IO_L15N_T2_DQS_16) |

## DIN 41612 backplane (provisional)

| pins | signal |
|---|---|
| a1, a2, b1, b2, c1, c2 | +12V (shared with the barrel jack) |
| a28, c28 | -12V (for analog cards, not connected on this board) |
| a30, c30 | +5V (for other cards, not connected on this board) |
| a3/b3/c3, a32/b32/c32, even b rows | GND |
| a15 | BP_RESET_N (STM32 PK5, open drain, 10k pull-up): resets every card |
| c15 | BP_ALERT_N (STM32 PG10, EXTI10, 10k pull-up): any card pulls low to flag an event |
| a17 | BP_SYNC_CLK (input, 3V3): 24.576 MHz from the backplane oscillator, one buffered line per slot |
| c17 | BP_SYNC (FPGA, 3V3): sync pulse / frame marker |
| a19, c19, a21 | BP_LINK0-2 (FPGA, 3V3): general link lines, e.g. a clocked serial link between FPGA cards |
| a23, c23 | BP_RS485_A / B: half-duplex RS-485 through a MAX3485 (U201), driven from the FPGA |
| a25, c25 | I2C1 SDA / SCL (STM32): slot power monitors on the backplane |
| a27, c27, a29 | slot address bits 0-2 on TCA9535 P14-P16 (10k pull-ups; the backplane grounds the 0 bits) |
| c5 / c6 | BP_CANH / BP_CANL (SN65HVD230, 120R via solder jumper) |

## debug and user headers

| header | pinout |
|---|---|
| MCU_SWD MIPI-10 | 1 3V3, 2 SWDIO, 3 GND, 4 SWCLK, 5 GND, 6 SWO, 9 GND, 10 NRST |
| MCU_UART 1x6 (FTDI) | GND, -, -, RX (from FTDI TXD), TX (to FTDI RXD), - |
| SOFTCORE_SWD MIPI-10 | same as MCU, driven by FPGA user IO (bank 16) |
| SOFTCORE_UART 1x6 (FTDI) | same as MCU UART |
| FPGA_JTAG 1x6 | VREF, GND, TCK, TDO, TDI, TMS (Digilent HS2 order) |
| PMODA / PMODB | Digilent 12-pin, 3V3, FPGA bank 13 |
| PMODC | Digilent 12-pin, 3V3, FPGA bank 16, 33R series |
| FFC fast port | 40-pin 0.5 mm, see above |
| MCU_BREAKOUT 2x20 | 24 STM32 GPIO (ADC, timers, SAI1, SDMMC1 on PC8-PC12/PD2), I2C1, FDCAN1, NRST, power |
