# connector pinouts

Generated from the schematic by `gen/conndoc.py`. Pins not listed are unconnected.

| ref | connector | signal pins |
|---|---|---|
| [J1](#j1) | 12V IN 5.5x2.1 | 2 of 3 |
| [J2](#j2) | BOOT0 | 2 of 2 |
| [J3](#j3) | MCU_SWD MIPI-10 | 8 of 10 |
| [J4](#j4) | MCU_SWD | 6 of 6 |
| [J5](#j5) | MCU_UART FTDI | 3 of 6 |
| [J6](#j6) | IOX_SPARE | 6 of 6 |
| [J7](#j7) | MCU_BREAKOUT | 22 of 40 |
| [J8](#j8) | USB-C HS | 15 of 17 |
| [J9](#j9) | USB-A HOST MIDI | 5 of 5 |
| [J10](#j10) | HR911105A | 8 of 13 |
| [J11](#j11) | CAN | 3 of 3 |
| [J12](#j12) | FPGA_JTAG Xilinx | 12 of 14 |
| [J13](#j13) | FPGA_JTAG 6p | 6 of 6 |
| [J14](#j14) | SOFTCORE_SWD MIPI-10 | 8 of 10 |
| [J15](#j15) | SOFTCORE_UART FTDI | 3 of 6 |
| [J16](#j16) | PMODA | 12 of 12 |
| [J17](#j17) | PMODB | 12 of 12 |
| [J18](#j18) | SFP cage | 21 of 21 |
| [J19](#j19) | SFP cage | 21 of 21 |
| [J20](#j20) | VITA57.1 HPC ASP-134486-01 | 259 of 400 |
| [J21](#j21) | DIN41612 C 3x32 BACKPLANE | 42 of 96 |
| [J22](#j22) | ACM_DAC_L | 2 of 2 |
| [J23](#j23) | DAC_L_PRB | 2 of 2 |
| [J24](#j24) | ACM_DAC_R | 2 of 2 |

## J1

12V IN 5.5x2.1

| pin | net |
|---|---|
| 1 | +12V_JACK |
| 2 | GND |
| 3 | - |

## J2

BOOT0

| pin | net |
|---|---|
| 1 | BOOT0 |
| 2 | +3V3 |

## J3

MCU_SWD MIPI-10

| pin | net |
|---|---|
| 1 | +3V3 |
| 2 | SWDIO |
| 3 | GND |
| 4 | SWCLK |
| 5 | GND |
| 6 | SWO |
| 7 | - |
| 8 | - |
| 9 | GND |
| 10 | NRST |

## J4

MCU_SWD

| pin | net |
|---|---|
| 1 | +3V3 |
| 2 | SWCLK |
| 3 | GND |
| 4 | SWDIO |
| 5 | NRST |
| 6 | SWO |

## J5

MCU_UART FTDI

| pin | net |
|---|---|
| 1 | GND |
| 2 | - |
| 3 | - |
| 4 | CONSOLE_RX |
| 5 | CONSOLE_TX |
| 6 | - |

## J6

IOX_SPARE

| pin | net |
|---|---|
| 1 | IOX_P14 |
| 2 | IOX_P15 |
| 3 | IOX_P16 |
| 4 | IOX_P17 |
| 5 | +3V3 |
| 6 | GND |

## J7

MCU_BREAKOUT

| net | pins |
|---|---|
| GND | 9, 10, 19, 20, 29, 30, 38 |
| +3V3 | 1, 39 |
| +5V | 2, 40 |
| MCU_PC10 | 21 |
| MCU_PC11 | 22 |
| MCU_PC12 | 23 |
| MCU_PE2 | 25 |
| MCU_PE5 | 28 |
| MCU_PE6 | 31 |
| I2C1_SCL | 33 |
| I2C1_SDA | 34 |
| FDCAN1_TX | 35 |
| FDCAN1_RX | 36 |
| NRST | 37 |

## J8

USB-C HS

| pin | net |
|---|---|
| A1 | GND |
| A4 | VBUS_HS |
| A5 | CC1 |
| A6 | USBHS_DP |
| A7 | USBHS_DM |
| A8 | - |
| A9 | VBUS_HS |
| A12 | GND |
| B1 | GND |
| B4 | VBUS_HS |
| B5 | CC2 |
| B6 | USBHS_DP |
| B7 | USBHS_DM |
| B8 | - |
| B9 | VBUS_HS |
| B12 | GND |
| SH | GND |

## J9

USB-A HOST MIDI

| pin | net |
|---|---|
| 1 | +5V_USBH |
| 2 | USBH_DM |
| 3 | USBH_DP |
| 4 | GND |
| SH | GND |

## J10

HR911105A

| pin | net |
|---|---|
| 1 | ETH_TXP |
| 2 | ETH_TXN |
| 3 | ETH_RXP |
| 4 | ETH_CT |
| 5 | ETH_CT |
| 6 | ETH_RXN |
| 7 | - |
| 8 | GND |
| 9 | - |
| 10 | - |
| 11 | - |
| 12 | - |
| SH | GND |

## J11

CAN

| pin | net |
|---|---|
| 1 | BP_CANH |
| 2 | BP_CANL |
| 3 | GND |

## J12

FPGA_JTAG Xilinx

| pin | net |
|---|---|
| 1 | GND |
| 2 | +3V3 |
| 3 | GND |
| 4 | FPGA_TMS |
| 5 | GND |
| 6 | FPGA_TCK |
| 7 | GND |
| 8 | FPGA_TDO |
| 9 | GND |
| 10 | FPGA_TDI |
| 11 | GND |
| 12 | - |
| 13 | GND |
| 14 | - |

## J13

FPGA_JTAG 6p

| pin | net |
|---|---|
| 1 | +3V3 |
| 2 | GND |
| 3 | FPGA_TCK |
| 4 | FPGA_TDO |
| 5 | FPGA_TDI |
| 6 | FPGA_TMS |

## J14

SOFTCORE_SWD MIPI-10

| pin | net |
|---|---|
| 1 | +3V3 |
| 2 | SC_SWDIO |
| 3 | GND |
| 4 | SC_SWCLK |
| 5 | GND |
| 6 | SC_SWO |
| 7 | - |
| 8 | - |
| 9 | GND |
| 10 | SC_NRST |

## J15

SOFTCORE_UART FTDI

| pin | net |
|---|---|
| 1 | GND |
| 2 | - |
| 3 | - |
| 4 | SC_UART_RX |
| 5 | SC_UART_TX |
| 6 | - |

## J16

PMODA

| pin | net |
|---|---|
| 1 | PMODA_IO1 |
| 2 | PMODA_IO5 |
| 3 | PMODA_IO2 |
| 4 | PMODA_IO6 |
| 5 | PMODA_IO3 |
| 6 | PMODA_IO7 |
| 7 | PMODA_IO4 |
| 8 | PMODA_IO8 |
| 9 | GND |
| 10 | GND |
| 11 | +3V3 |
| 12 | +3V3 |

## J17

PMODB

| pin | net |
|---|---|
| 1 | PMODB_IO1 |
| 2 | PMODB_IO5 |
| 3 | PMODB_IO2 |
| 4 | PMODB_IO6 |
| 5 | PMODB_IO3 |
| 6 | PMODB_IO7 |
| 7 | PMODB_IO4 |
| 8 | PMODB_IO8 |
| 9 | GND |
| 10 | GND |
| 11 | +3V3 |
| 12 | +3V3 |

## J18

SFP cage

| pin | net |
|---|---|
| 1 | GND |
| 2 | SFP0_TX_FAULT |
| 3 | SFP0_TX_DIS |
| 4 | SFP0_SDA |
| 5 | SFP0_SCL |
| 6 | SFP0_MOD_ABS |
| 7 | SFP0_RS |
| 8 | SFP0_LOS |
| 9 | GND |
| 10 | GND |
| 11 | GND |
| 12 | SFP0_RD_N |
| 13 | SFP0_RD_P |
| 14 | GND |
| 15 | +3V3_SFP0 |
| 16 | +3V3_SFP0 |
| 17 | GND |
| 18 | SFP0_TD_P |
| 19 | SFP0_TD_N |
| 20 | GND |
| CAGE | GND |

## J19

SFP cage

| pin | net |
|---|---|
| 1 | GND |
| 2 | SFP1_TX_FAULT |
| 3 | SFP1_TX_DIS |
| 4 | SFP1_SDA |
| 5 | SFP1_SCL |
| 6 | SFP1_MOD_ABS |
| 7 | SFP1_RS |
| 8 | SFP1_LOS |
| 9 | GND |
| 10 | GND |
| 11 | GND |
| 12 | SFP1_RD_N |
| 13 | SFP1_RD_P |
| 14 | GND |
| 15 | +3V3_SFP1 |
| 16 | +3V3_SFP1 |
| 17 | GND |
| 18 | SFP1_TD_P |
| 19 | SFP1_TD_N |
| 20 | GND |
| CAGE | GND |

## J20

VITA57.1 HPC ASP-134486-01

| net | pins |
|---|---|
| GND | 161 pins (A1 ... K39) |
| +12V_MEZZ | C35, C37 |
| +3V3 | D32 |
| +3V3_MEZZ | C39, D36, D38, D40 |
| VADJ | E39, F40, G39, H40 |
| MEZZ_DP1_M2C_P | A2 |
| MEZZ_DP1_M2C_N | A3 |
| MEZZ_DP1_C2M_P | A22 |
| MEZZ_DP1_C2M_N | A23 |
| MEZZ_DP0_C2M_P | C2 |
| MEZZ_DP0_C2M_N | C3 |
| MEZZ_DP0_M2C_P | C6 |
| MEZZ_DP0_M2C_N | C7 |
| MEZZ_LA06_P | C10 |
| MEZZ_LA06_N | C11 |
| MEZZ_LA10_P | C14 |
| MEZZ_LA10_N | C15 |
| MEZZ_LA14_P | C18 |
| MEZZ_LA14_N | C19 |
| MEZZ_LA18_CC_P | C22 |
| MEZZ_LA18_CC_N | C23 |
| MEZZ_LA27_P | C26 |
| MEZZ_LA27_N | C27 |
| I2C1_SCL | C30 |
| I2C1_SDA | C31 |
| MEZZ_PG_C2M | D1 |
| MEZZ_GBTCLK0_M2C_P | D4 |
| MEZZ_GBTCLK0_M2C_N | D5 |
| MEZZ_LA01_CC_P | D8 |
| MEZZ_LA01_CC_N | D9 |
| MEZZ_LA05_P | D11 |
| MEZZ_LA05_N | D12 |
| MEZZ_LA09_P | D14 |
| MEZZ_LA09_N | D15 |
| MEZZ_LA13_P | D17 |
| MEZZ_LA13_N | D18 |
| MEZZ_LA17_CC_P | D20 |
| MEZZ_LA17_CC_N | D21 |
| MEZZ_LA23_P | D23 |
| MEZZ_LA23_N | D24 |
| MEZZ_LA26_P | D26 |
| MEZZ_LA26_N | D27 |
| MEZZ_PG_M2C | F1 |
| MEZZ_CLK1_M2C_P | G2 |
| MEZZ_CLK1_M2C_N | G3 |
| MEZZ_LA00_CC_P | G6 |
| MEZZ_LA00_CC_N | G7 |
| MEZZ_LA03_P | G9 |
| MEZZ_LA03_N | G10 |
| MEZZ_LA08_P | G12 |
| MEZZ_LA08_N | G13 |
| MEZZ_LA12_P | G15 |
| MEZZ_LA12_N | G16 |
| MEZZ_LA16_P | G18 |
| MEZZ_LA16_N | G19 |
| MEZZ_LA20_P | G21 |
| MEZZ_LA20_N | G22 |
| MEZZ_LA22_P | G24 |
| MEZZ_LA22_N | G25 |
| MEZZ_LA25_P | G27 |
| MEZZ_LA25_N | G28 |
| MEZZ_LA29_P | G30 |
| MEZZ_LA29_N | G31 |
| MEZZ_LA31_P | G33 |
| MEZZ_LA31_N | G34 |
| MEZZ_LA33_P | G36 |
| MEZZ_LA33_N | G37 |
| MEZZ_PRSNT_L | H2 |
| MEZZ_CLK0_M2C_P | H4 |
| MEZZ_CLK0_M2C_N | H5 |
| MEZZ_LA02_P | H7 |
| MEZZ_LA02_N | H8 |
| MEZZ_LA04_P | H10 |
| MEZZ_LA04_N | H11 |
| MEZZ_LA07_P | H13 |
| MEZZ_LA07_N | H14 |
| MEZZ_LA11_P | H16 |
| MEZZ_LA11_N | H17 |
| MEZZ_LA15_P | H19 |
| MEZZ_LA15_N | H20 |
| MEZZ_LA19_P | H22 |
| MEZZ_LA19_N | H23 |
| MEZZ_LA21_P | H25 |
| MEZZ_LA21_N | H26 |
| MEZZ_LA24_P | H28 |
| MEZZ_LA24_N | H29 |
| MEZZ_LA28_P | H31 |
| MEZZ_LA28_N | H32 |
| MEZZ_LA30_P | H34 |
| MEZZ_LA30_N | H35 |
| MEZZ_LA32_P | H37 |
| MEZZ_LA32_N | H38 |

## J21

DIN41612 C 3x32 BACKPLANE

| net | pins |
|---|---|
| GND | 20 pins (a3 ... c32) |
| +12V_JACK | a1, a2, b1, b2, c1, c2 |
| BP_RESET_N | a15 |
| BP_SYNC_CLK | a17 |
| BP_LINK0 | a19 |
| BP_LINK2 | a21 |
| BP_RS485_A | a23 |
| I2C1_SDA | a25 |
| IOX_P14 | a27 |
| IOX_P16 | a29 |
| BP_CANH | c5 |
| BP_CANL | c6 |
| BP_ALERT_N | c15 |
| BP_SYNC | c17 |
| BP_LINK1 | c19 |
| BP_RS485_B | c23 |
| I2C1_SCL | c25 |
| IOX_P15 | c27 |

## J22

ACM_DAC_L

| pin | net |
|---|---|
| 1 | Net-(J22-In) |
| 2 | GND |

## J23

DAC_L_PRB

| pin | net |
|---|---|
| 1 | STM32_DAC1_OUT1 |
| 2 | GND |

## J24

ACM_DAC_R

| pin | net |
|---|---|
| 1 | Net-(J24-In) |
| 2 | GND |
