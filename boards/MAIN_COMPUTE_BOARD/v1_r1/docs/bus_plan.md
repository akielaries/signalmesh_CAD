# bus routing plan

Where each STM32 / FPGA bus runs and on which layer.

## Geometry

| item | where |
|---|---|
| STM32 U11 | centre (158, 99), body x 150-166, y 91-107, 0.8 mm ball pitch |
| FPGA U100 | body x 109.5-134.5, y 79.5-104.5, 1.0 mm ball pitch |
| corridor between them | x 134.5-150 (about 15 mm wide) |
| USB PHY U13 | (155.3, 120.1), bottom side |
| QSPI flash U18 | (160.0, 110.5), just south of the STM32 |

Signal layers: F, In2 (GND above and below), In5 (power above, GND below), B. In2 and In5 are the bus
layers; F and B are best kept for short escapes and local links.

## Bundles

| bundle | colour | nets | STM32 side | FPGA balls | suggested route |
|---|---|---|---|---|---|
| FMC data D0-D15 | cyan | 16 | 14 west, 2 east | x 129.5-132.5, y 94.5-102.5 (east edge of the FPGA) | **In2, south band** (y about 95-105): straight across the corridor. Order is fixed: these balls are also the FPGA configuration (SelectMAP) data pins |
| FMC address A0-A18 | orange | 19 | 9 west, 6 north, 4 south | x 123.5-132.5, y 87.5-90.5 (north-east of the FPGA) | **In2, north band** (y about 86-92): west-side balls go straight north-west, north-side balls leave north and turn west. The 4 south-side ones wrap round the west edge on In5 |
| FMC data D16-D31 | green | 16 | 5 west, 7 east, 2 north, 2 south | x 123.5-128.5, y 93.5-102.5 | **In5, middle band** (y about 93-102) for the west ones; the east-edge ones wrap round the north side on In5 above the control bundle |
| FMC control | red | 9 (NOE, NWE, NE1, NWAIT, NBL0-3, CLK) | all 9 on the east edge | x 125.5-132.5, y 93.5-100.5 | **In5, north wrap**: leave the east edge, run north round the STM32 (y about 88-90), then west across the corridor. FMC_CLK is a clock: keep it short and away from the data bundles |
| ULPI | purple | 12 | spread, x 151.6-164, y 93-103 | to U13 on the bottom, about 20 mm south | **In5 then B**: run south down the STM32's west side, drop to B.Cu near U13. 60 MHz: keep the 12 within a few mm of each other |
| QSPI | pink | 6 | x 154-164, y 93-104 | to U18, just south of the STM32 | routed 2026-12-29: straight south under the package, four on B.Cu, CLK on In2, NCS on In5. The second flash (U19) was removed |
| STM32-FPGA config and misc | yellow | 11 | various | various | low speed: route last, in whatever space is left |

The bands are suggestions: if a bundle fits better elsewhere once you start, move it. The rule that
matters is one bundle, one layer through the corridor, with layer changes only at the chips.

## Status, 2026-12-29 (FMC complete, see fourth pass)

First pass, routed and installed (DRC clean; see the second pass below for the current count):

| bundle | nets | how |
|---|---|---|
| QSPI | 6 | south under the STM32: B.Cu columns x 155.6, 156.4, 158.0, 158.4 and NCS at 159.6; CLK In2 column 155.6. The five B.Cu lanes bend east together into the 24-ball flash (256 MB since 2026-12-29) |
| FMC D4-D15 | 12 | F: D4 D5 D10 D13 D15 D14. In2: D6 D9 D12. In5: D7 D8. B: D11. One shared bend at x 149.4, straight lanes to the fixed SelectMAP balls |
| FMC address, west | 8 | F: A10 A11. In2: A6 A7 A8. B: A16 A17 A18, which run north under the package in B.Cu columns x 153.2, 154.0, 154.8 before turning west |
| MCU UART pair, RDWR_B | 3 | In5 below the data lanes (UART_TX, UART_RX); RDWR_B on In2 with its pull-up R70 fed on B.Cu |
| FFC_IO0-7 | 8 | F: FPGA top row straight to J20, one level per net (y 78.74-80.5); the thin front +1V8 links that sat there were redundant and are gone |
| LED resistors | - | R38, R39 moved beside D5, D6; the long resistor-to-LED routes are gone |
| VCAP | - | C76, C77 at the package edge on the back; the west VCAP ball is tied by one In5 track along y 101.42 |

FPGA balls changed for the address group (bank 15 only): G20 A6, H20 A7, H18 A8, G18 A18, H17 A17,
J16 A16, J22 A10, K22 A11, G16 A0, G15 A5, H15 A1, G13 A4. Schematic, `gen/dfpga.py` (FMC_A_LANES),
`fpga/mcb_pins.xdc` and `docs/pinout.md` match. Several of these moved again in the second pass
(FMC_MOVES in `gen/dfpga.py`); `docs/pinout.md` has the current balls.

Three channel capacitors (C154, C159, C162) and C69 moved south to x 140-145, y 104-107.

### What the routed lanes now fix

- West edge of the STM32 (x 149.4-149.9, y 95.8-106.3) carries east-west lanes on all four signal
  layers. Nothing can run north-south there any more. ULPI balls in the north-west corner cannot go
  down the west side as the table above suggested.
- Under the package, B.Cu columns x 153.2-154.8 (address) and 155.6-158.4 (QSPI), the In2 column
  155.6 and the In5 row y 101.42 (VCAP link) are taken.
- Lane order per layer is fixed by what is there: a new lane on F, In2 or B can only arrive at the
  FPGA above the address band (rows 86.5 and up) or below the data band (row 103 and down).
  In5 is open above D7 (row 96.0) and below D8 (row 97.5).

Tried and dropped: FPGA_IRQ0 on F below the data band. Power vias at (160.0, 105.0), (160.0, 105.8) and
(160.8, 105.8) close both south gaps at ball F16, and C162, C163 sit in the lane. The four FPGA_LED nets
need to cross the front +1V8 feed and the GTP escape west of the FPGA; left open.

### FMC, second pass (2026-12-29 midday)

198 connections open on the board; 39 of 59 FMC nets are routed.

| group | nets | how |
|---|---|---|
| north, In5 | A0 A1 A2 A4 D29 D2 D3 | one ball row each straight west under the STM32 (rows 92.6-98.2), landing on FPGA rows 87.5-94.5; D7 re-laid one row lower |
| north, In2 | D30 D31 D28 NBL3 NBL2 | two ball rows plus three lines round the north-east corner inside the courtyard; A6-A8 re-landed just above the data rows |
| D0, D1 | 2 | fan-out via, short In2 hop west, B.Cu column north to the west exit, B.Cu lane; D0 reaches P22 on F from a via at (138.0, 95.5), D1 reaches R22 on In2 through the last via site at (133.0, 95.0) |
| south entry, In5 | A12 A13 A14 A15 D21 D27 | leave the STM32 on rows 104.6/105.4 and the south moat, run west at y 107.3-108.6 below the channel capacitor vias, turn north into FPGA columns x 127.4-129.4 |

Decided and done without asking:

- Any FMC net except D0-D15 may sit on any 3.3 V bank ball. Moves are listed in `gen/dfpga.py`
  (FMC_MOVES) and applied to the schematic, `fpga/mcb_pins.xdc` and `docs/pinout.md` by
  `gen/fpga_move.py`, `gen/fmc_lift_balls.py` and `gen/pins_apply.py`. x32 SelectMAP is given up;
  x16 on D0-D15 stays.
- The redundant second PG_1V8 branch (through the FPGA field, across the channel and along the
  STM32 north edge) is removed; PG_1V8 is still fully connected.
- The VCAP In5 link stays. Whether the VCAP balls may be left untied outside the package was not
  confirmed against the ST documents, so a third capacitor was not added and the link was not cut.

### FMC, third pass (2026-12-29 afternoon)

190 connections open on the board; 47 of 59 FMC nets are routed.

| group | nets | how |
|---|---|---|
| QSPI_CLK | 1 | off In2: short In2 hop along ball row 95.0, then B.Cu column x 161.2 beside the other QSPI lanes; R61 sits under the flash beside the NCS via and takes +3V3 from the flash supply via |
| south entry, In2 | D20 D18 | rows 103.0 and 105.4, FPGA columns x 128.6 and 127.4 |
| east balls, In2 | NE1 CLK D26 D23 D25 | In2 columns x 160.4, 161.2, 163.6, 164.4 and the east moat down to the south moat (y 106.7-107.73), west below the capacitor vias, FPGA columns x 124.4-126.6 |
| east balls, In5 | D24 | column x 164.4, moat line y 108.0, FPGA column x 126.4 |

FMC_CLK is on U15 (IO_L14P_T2_SRCC_13), a clock-capable P pin; it needs a BUFG because the data
pins are spread over banks 13-16.

Later the same day: A3 on In2 ball row 95.0 (lands on L18; A6 re-landed on L16 as the second track of
FPGA row 91.5; the QSPI_CLK hop moved to ball row 94.2), and NBL0 on In5 ball row 96.6, the last free
row across the package (lands on M22; BP_RS485_TX moved from M22 to H22). 188 open, 49 of 59.

### FMC, fourth pass (2026-12-29 evening): bus complete

All 59 FMC nets are routed. DRC: 0 new violations against the previous board, parity 0, ERC unchanged (40),
178 open connections left on the board, none of them FMC.

| net | STM32 exit | lane | FPGA ball |
|---|---|---|---|
| D16 | front, between the outer balls on line 102.6 | F line 99.5 | W22 |
| D10 | front (as before) | F line 98.5, one line north | V22 |
| D17 | In5 row 102.2 (was D16's) | In5 line 99.5 | W19 |
| D19 | In2 row 102.2 | In2 line 103.0, straight into the via | AB20 |
| D22 | In5 south moat 108.004 | band 108.824 | V15 |
| D24 | In5 south moat 108.258 (moved one line) | band 109.078 | T15 |
| NWE | In2 row 99.8, column 158.8, moat 106.7 | band 107.808 | R17 |
| NWAIT | In2 row 100.6, column 159.6, moat 106.96 | band 108.062 | U16 |
| NOE | front, east out of the outer column, down x 166.3, via (166.3,108.49) | In2 band 109.586, outermost | N13 |
| NBL1 | In2 row 95.8 | channel 91.6 | L16 |
| A9 | In5 row 100.2 | channel 96.5 | T19 |
| A5 | back, column 158.8 north, moat 91.5 | B channel to row 86.5 | G15 |

Other pin moves made to fit these: D18 -> Y17, D25 -> R14, A6 -> M18, PMODA_IO1 Y17 -> Y21, FPGA_IRQ0 AB20 -> V20.
The xdc, pinout and gen/dfpga.py FMC_MOVES carry all of them.

Changes to non-FMC copper, all mine from earlier passes:

- R70 (RDWR_B pull-up) moved to the back at the FPGA end (130.49..131.51, 104.0); its two vias and the B column
  beside the STM32 are gone. RDWR_B now leaves its outer ball on the front to a moat via at (150.5,101.8).
- R67's +3V3 via moved 0.5 south to (154.16,109.25); the idle +3V3 via at (153.04,109.48) is removed.
- QSPI_CLK In2 hop now ends at via (161.6,95.4) instead of (160.8,96.2).
- The five In2 south lanes (NE1, CLK, D26, D23, D25) were re-spaced one or two lines south for NWE and NWAIT.

Not touched: USBH_DP (In2) and USBH_OC_N (In5) east of the STM32. NOE goes round them on the front.

Things to know:

- NOE runs about 7 mm on the front outside the east courtyard edge before it drops to In2.
- NOE's In2 column inside the FPGA is 124.4; D25 is beside it on 124.6 and D23 on 125.4.
- D16 uses the front channel between RDWR_B and ULPI_D6 (line 102.6). ULPI_D5 and CONSOLE_RX, both still
  unrouted second-column balls, have lines 103.4 and 104.2 left for the same kind of exit.
- FMC_CLK is on U15 (SRCC) and needs a BUFG.
- VCAP: the In5 link between the VCAP balls is unchanged and still unverified against the datasheet.
