# hardware reference

Everything a user of this open board needs to plug in, debug and bring up. Positions
are measured from the front-top corner of the card (front panel on the left, card guides
along the top and bottom edges). Generated from the board file.

## front panel (top to bottom)

| connector | ref | function |
|---|---|---|
| 5.5 x 2.1 mm barrel jack | J1 | 12 V in, centre positive. Same net as DIN a1-c2, use one source |
| SFP cage | J18 | GTP lane 0, up to 6.25 Gb/s (1G/2.5G SFP, direct-attach cables) |
| SFP cage | J19 | GTP lane 1 |
| RJ45 with magnetics | J10 | 10/100 Ethernet, LAN8742A RMII to the STM32 |
| USB-A host | J9 | STM32 OTG_FS host, 5 V 0.5 A switched VBUS (USB-MIDI keyboards, storage) |
| USB-C | J8 | STM32 OTG_HS device through USB3300 ULPI PHY, 480 Mb/s (updates, UAC2, console) |

## rear

| connector | ref | function |
|---|---|---|
| DIN 41612 type C 3x32 male, right angle | J21 | backplane: power, CAN-FD, global reset / alert, FPGA sync clock / pulse and three link lines. See [pinout](pinout.md) |

## debug and programming

| header | ref | use |
|---|---|---|
| MIPI-10 1.27 mm | J3 | STM32 SWD + SWO + reset (Black Magic Probe, ST-LINK, J-Link) |
| 1x6 2.54 mm FTDI order | J5 | STM32 console UART (USART1) |
| 1x2 2.54 mm | J2 | BOOT0: jumper to boot the ST system bootloader (USB DFU) |
| 1x6 2.54 mm | J13 | FPGA JTAG, Digilent HS2 order |
| MIPI-10 1.27 mm | J14 | soft-core SWD on FPGA user IO (bank 16), Black Magic Probe |
| 1x6 2.54 mm FTDI order | J15 | soft-core console UART on FPGA user IO |

All headers are 3.3 V. Pin 1 of the FTDI-order headers is GND; a 3.3 V FTDI cable plugs
in with its black wire on pin 1. VCC (pin 3) is not connected so the cable cannot back-power
the board.

## buttons and LEDs

| ref | name | function |
|---|---|---|
| D3 | RED 12V | 12 V present |
| D4 | GREEN 3V3 | 3.3 V rail up |
| D5 | GREEN | user LED, driven by MCU_LED0 |
| D6 | BLUE | user LED, driven by MCU_LED1 |
| D7 | GREEN DONE | FPGA configured (DONE high) |
| D8 | GREEN | user LED, driven by FPGA_LED0 |
| D9 | GREEN | user LED, driven by FPGA_LED1 |
| D10 | GREEN | user LED, driven by FPGA_LED2 |
| D11 | GREEN | user LED, driven by FPGA_LED3 |
| SW1 | MCU_RESET | STM32 reset (NRST) |
| SW3 | FPGA_PROG | pulls PROGRAM_B low: FPGA clears and waits to be reconfigured |

## expansion headers

| header | ref | use |
|---|---|---|
| Pmod 2x6 socket | J16 | FPGA bank 13, Digilent 12-pin, 3.3 V |
| Pmod 2x6 socket | J17 | FPGA bank 13 |
| Pmod 2x6 SMD socket (bottom side) | J25 | Pmod C: FPGA bank 16, 33 R series resistors R147-R154 |
| 40-pin 0.5 mm FFC (Hirose FH12-40S-0.5SH) | J20 | fast port: 7 pairs + clock pair + 8 IO on FPGA bank 16, 3V3, 5V through F3 (0.5 A polyfuse) |
| 2x20 2.54 mm | J7 | STM32 breakout: 6 GPIO (PC10-PC12, PE2, PE5, PE6), I2C1, FDCAN1, NRST, 3V3, 5V; other signal pins NC (trimmed for layout) |
| 1x6 2.54 mm | J6 | TCA9535 spare GPIO P14-P17 |
| 1x3 2.54 mm | J11 | CAN-FD bus (also on the DIN). Solder jumper JP1 adds 120 R termination |

## audio and analog

| connector | ref | signal |
|---|---|---|
| u.fl | J22 | FPGA audio left: CS4344, OPA1656 buffer (gain 1.5), 10 uF + 100 R out |
| u.fl | J24 | FPGA audio right |
| u.fl | J23 | STM32 DAC1 channel 1 (PA4), unbuffered |

## test points

Rails, power-goods and the FPGA/STM32 status lines are 1.5 mm pads on the bottom side,
each placed under the part that sources it and labelled on the bottom silkscreen with
what it measures. They are flat, so they respect the bottom height limit and can be
reached by a bed-of-nails fixture. Four GND loops (Keystone 5015) on the top side take a
scope ground clip: in the power corner, by the debug headers, on the STM32 side and in the
audio corner. See [bring-up](bringup.md) for the power-on order.

| label | ref | net | expect | location |
|---|---|---|---|---|
| 12V | TP2 | +12V | 12 V (after fuse, reverse FET and shunt) | x 138 mm, y 18 mm, bottom side |
| 5V | TP3 | +5V | 5.0 V | x 43 mm, y 67 mm, bottom side |
| 3V3 | TP4 | +3V3 | 3.3 V | x 40 mm, y 75 mm, bottom side |
| 1V0 | TP5 | +1V0 | 1.00 V | x 42 mm, y 57 mm, bottom side |
| 1V8 | TP6 | +1V8 | 1.80 V | x 46 mm, y 57 mm, bottom side |
| 1V35 | TP7 | +1V35 | 1.35 V | x 52 mm, y 70 mm, bottom side |
| MGTAVCC | TP11 | +1V0_MGT | 1.00 V | x 54 mm, y 51 mm, bottom side |
| MGTAVTT | TP12 | +1V2_MGT | 1.20 V | x 50 mm, y 52 mm, bottom side |
| 5VA | TP13 | +5V_AUD | 5.0 V | x 135 mm, y 77 mm, bottom side |
| 3V3A | TP14 | +3V3_AUD | 3.3 V | x 132 mm, y 69 mm, bottom side |
| VTT | TP28 | VTT_DDR | 0.675 V | x 46 mm, y 74 mm, bottom side |
| VREF | TP29 | VREF_DDR | 0.675 V | x 57 mm, y 70 mm, bottom side |
| PG5V | TP15 | PG_5V | high (5 V) when 5V is good | x 37 mm, y 62 mm, bottom side |
| PG1V0 | TP16 | PG_1V0 | high (5 V) when 1V0 is good | x 39 mm, y 68 mm, bottom side |
| PG1V8 | TP17 | PG_1V8 | high (5 V) when 1V8 is good | x 47 mm, y 67 mm, bottom side |
| PG3V3 | TP18 | PG_3V3 | high (5 V) when 3V3 is good | x 34 mm, y 94 mm, bottom side |
| DONE | TP26 | FPGA_DONE | high after the FPGA is configured | x 72 mm, y 27 mm, bottom side |
| INIT | TP27 | FPGA_INIT_B | high once the FPGA has cleared its memory | x 72 mm, y 58 mm, bottom side |
| NRST | TP25 | NRST | 3.3 V, low while the STM32 is in reset | x 98 mm, y 50 mm, bottom side |
| GND | TP21 | GND | 0 V | x 47 mm, y 94 mm |
| GND | TP22 | GND | 0 V | x 133 mm, y 64 mm |
| GND | TP23 | GND | 0 V | x 133 mm, y 58 mm |
| GND | TP24 | GND | 0 V | x 135 mm, y 88 mm |

## clocks on the board

| ref | frequency | drives |
|---|---|---|
| X1 | 100MHz 3V3 CMOS | SYSCLK_100M |
| X2 | 24.576MHz 3V3 CMOS | AUD_CLK_48K |
| X3 | 22.5792MHz 3V3 CMOS | AUD_CLK_44K |
| X4 | 125MHz LVDS | REFCLK0_OSC_N, REFCLK0_OSC_P |
| Y1 | 25MHz 8pF | HSE_IN, HSE_OUT |
| Y2 | 32.768kHz 6pF | LSE_IN, LSE_OUT |
| Y3 | 24MHz 12pF | ULPI_XI, ULPI_XO |
| Y4 | 25MHz 10pF | ETH_XI, ETH_XO |

## connector pinouts

See [connectors.md](connectors.md): every connector, generated from the schematic.

<!-- row for the "expansion headers" table -->
| 20-pin 0.5 mm FFC (Hirose FH12-20S-0.5SH, bottom side) | J26 | OSC_CTRL panel: 4-bit mux address OSC_SEL0-3 from the FPGA, both mux outputs into XADC VAUX7/VAUX12, 3V3 through F4 (0.5 A polyfuse) |

<!-- paragraph under "connector pinouts" -->
### OSC_CTRL panel (J26)

J26 is a 20-pin 0.5 mm FFC (Hirose FH12-20S-0.5SH, bottom contact) on the bottom side,
north-west of the FPGA, cable opening toward the top edge. It carries the OSC_CTRL
panel's J5 pinout pin 1 to pin 1: 1, 6, 8, 10, 11, 16, 18, 20 and the mounting pads
GND; 2-5 SEL_A0-3; 7 OSC_MUXA; 9 and 19 +3V3_OSC (+3V3 through F4, 0.5 A polyfuse);
12-15 SEL_B0-3; 17 OSC_MUXB. The panel has two CD74HC4067 16:1 muxes (15 pots,
3 switches) powered from this 3V3. Both muxes share one address: this board ties
SEL_An to SEL_Bn at J26, and the FPGA drives OSC_SEL0-3 (LVCMOS33) on D15 (bank 16),
M3, E3 and E2 (bank 35). Each address step presents one channel of each mux, read by
the XADC in unipolar mode. Each output goes through 24k (R155/R157, 1%) to the VAUXP
ball, with 10k (R156/R158, 1%) and 1 nF C0G (C311/C312) to GND there: 0-3.3 V reads
as 0-0.971 V (full scale 1.0 V at 3.40 V). OSC_MUXA is VAUX7 (VAUXP K2, VAUXN J2),
OSC_MUXB is VAUX12 (VAUXP C2, VAUXN B2); both VAUXN balls are tied to GND. The source
impedance is 7.1 kohm with 1 nF, so allow about 70 us after changing the address
before converting, then read VAUX7 and VAUX12 in sequence. Cable: J26 is bottom contact, so at J26 the cable's exposed contacts face
this board. J5 (GCT FFC2B28) contacts both faces, so a Type A (same-side) and a Type B
(opposite-side) cable both mate; use Type A and lay the cable so the pin 1 edge lands
on pin 1 at both ends. Check pin 1 to pin 1 with a meter before power-up.
