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

## Status, 2026-12-29

Routed and installed (DRC clean, 218 connections still open on the board):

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
`fpga/mcb_pins.xdc` and `docs/pinout.md` match.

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

### Open decisions (not done, need a yes or no)

1. **FMC D16-D31 balls.** They sit on SelectMAP D16-D31, but configuration uses x16 (D0-D15) only.
   Keeping them fixed forces D16-D20 (south-west STM32 balls) to cross D4-D12, which no layer allows.
   Recommendation: free D16-D31 and the nine control nets to be permuted inside bank 14, and give up
   x32 SelectMAP.
2. **Third VCAP capacitor.** The west VCAP ball has no capacitor of its own; its In5 link blocks
   every In5 column under the package. A third 2.2 uF at that ball removes the link.
3. **North side of the STM32** (y 84-91): about 40 capacitor vias, PG_1V8 and the crystal nets on
   four layers. The 14 north and north-east FMC balls cannot be laned through it. It needs the
   100 nF capacitors pulled into an ordered row (or under the package) and the crystal nets put on
   one layer first.

### Proposed assignment for the remaining 40 FMC nets

- In5 across the channel becomes the wrap layer: north-wrap nets arrive above row 96.0, south-wrap
  nets below row 97.5, two 0.1 mm tracks per ball row inside the FPGA. PG_1V8 has to move off
  y 94.02 first.
- Address A0-A5, A9, A12-A15: remaining bank 15 balls, arriving above the address band; needs the
  north side cleared.
- D0-D3 (fixed balls P22, R22, P21, R21): the XADC capacitor C147 and a +3V3 via at (132.0, 94.0)
  block their front-layer exits; move those two first.
- STM32 balls with no fan-out via yet: D17, D19, D0, A12 and the outer-ring east balls.
