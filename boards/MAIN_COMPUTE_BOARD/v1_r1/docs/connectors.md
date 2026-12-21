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
| [J12](#j12) | FPGA_JTAG Xilinx | 12 of 14 |
| [J13](#j13) | FPGA_JTAG 6p | 6 of 6 |
| [J14](#j14) | SOFTCORE_SWD MIPI-10 | 8 of 10 |
| [J15](#j15) | SOFTCORE_UART FTDI | 3 of 6 |
| [J16](#j16) | PMODA | 12 of 12 |
| [J17](#j17) | PMODB | 12 of 12 |
| [J18](#j18) | SFP cage | 21 of 21 |
| [J19](#j19) | SFP cage | 21 of 21 |
| [J20](#j20) | FFC 40p 0.5mm FH12-40S-0.5SH | 41 of 41 |
| [J21](#j21) | DIN41612 C 3x32 BACKPLANE | 42 of 96 |
| [J22](#j22) | ACM_DAC_L | 2 of 2 |
| [J23](#j23) | DAC_L_PRB | 2 of 2 |
| [J24](#j24) | ACM_DAC_R | 2 of 2 |
| [J25](#j25) | PMODC | 12 of 12 |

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

FFC 40p 0.5mm FH12-40S-0.5SH

| net | pins |
|---|---|
| GND | 14 pins (1 ... MP) |
| +3V3 | 38, 39 |
| +5V_FFC | 40 |
| FFC_D0_P | 2 |
| FFC_D0_N | 3 |
| FFC_D1_P | 5 |
| FFC_D1_N | 6 |
| FFC_D2_P | 8 |
| FFC_D2_N | 9 |
| FFC_D3_P | 11 |
| FFC_D3_N | 12 |
| FFC_D4_P | 14 |
| FFC_D4_N | 15 |
| FFC_D5_P | 17 |
| FFC_D5_N | 18 |
| FFC_D6_P | 20 |
| FFC_D6_N | 21 |
| FFC_CLK_P | 23 |
| FFC_CLK_N | 24 |
| FFC_IO0 | 26 |
| FFC_IO1 | 27 |
| FFC_IO2 | 29 |
| FFC_IO3 | 30 |
| FFC_IO4 | 32 |
| FFC_IO5 | 33 |
| FFC_IO6 | 35 |
| FFC_IO7 | 36 |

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

## J25

PMODC

| pin | net |
|---|---|
| 1 | PMOD_IO0 |
| 2 | PMOD_IO4 |
| 3 | PMOD_IO1 |
| 4 | PMOD_IO5 |
| 5 | PMOD_IO2 |
| 6 | PMOD_IO6 |
| 7 | PMOD_IO3 |
| 8 | PMOD_IO7 |
| 9 | GND |
| 10 | GND |
| 11 | +3V3 |
| 12 | +3V3 |
