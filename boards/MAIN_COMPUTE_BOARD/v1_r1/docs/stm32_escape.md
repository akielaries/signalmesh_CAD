# STM32 (U11) escape plan

Draft, 2026-12-28. Work happens on a scratch copy; `v1_r1` is not changed until a result is
better than the current board.

## the problem in numbers

U11 is a 17 x 17 ball, 0.8 mm pitch BGA at (158, 99.4). 131 balls carry signals.

- 82 of them go west (to the FPGA or past it), 31 south, 12 east, 6 north.
- by position, the balls are spread evenly: 39 nearest the west edge, 38 east, 30 north, 24 south.
- so 91 of 131 balls sit on the wrong side of the package for where their net goes. This is
  fixed by the STM32 pinout (FMC, ULPI and RMII pins are scattered); only the FPGA end can swap.
- one edge has 17 ball lines. On an inner layer a ball line carries one 0.1 mm track between
  the dogbone vias, so an edge passes 17 tracks per layer: 51 on In2 + In5 + B.Cu, plus the
  outer ring on F.Cu. West demand (82) is more than the west edge can pass (about 55).

The existing escape was made in routing order, not planned: dogbone vias are shifted off the
cell centres in places, 18 signal balls have no via at all and leave on F.Cu between pads, and
+3V3_VDDA, VCAP, +3V3_AUD and PG_1V8 tracks cross the channels on signal layers.

## exit plan per bus

| bus | balls | goes to | exit edge | layer | note |
|---|---|---|---|---|---|
| FMC data (D0-D31) | 32 | FPGA, west | W, overflow N and S | In2, then In5 | first pick of the west edge |
| FMC control (NE, NOE, NWE, NBL, NWAIT, CLK) | 9 | FPGA, west | W, overflow N and S | In2, then In5 | all 9 balls are on the east edge today: longest crossings |
| FMC address (A0-A18) | 19 | FPGA, west | N and S, then turn west | In2, then In5 | keeps the west edge for data |
| ULPI | 12 | USB PHY U13, south | S, overflow W | In2 | |
| QSPI | 10 | flashes U18 / U19, under the package south side | S | In5 or B.Cu | flashes are on the bottom, so B.Cu is direct |
| RMII / MDIO | 9 | PHY U17, far west | N, then west along the top of the corridor | In2 | longest nets on the board (76 mm) |
| FPGA config, IRQ, reset | 9 | FPGA and its resistors, west | S, overflow W | In5 | slow, kept off In2 |
| MCU UART to FPGA | 2 | FPGA, west | S | In5 | |
| MCU header, backplane, CAN, I2C | 14 | J7 / J21 / U20, east | E | In5, F.Cu | |
| SWD, console, NRST, BOOT0 | 8 | headers south | S or E | In5, F.Cu | |
| HSE / LSE crystals | 4 | crystals north | N | F.Cu | stay on the top layer, short |
| USB FS host | 2 | U16 / J9, far west | S | In2 | |

Rules for all of it:

- one net per ball line per layer per edge; innermost balls are planned first.
- 0.1 mm tracks and 0.09 mm clearance only inside the package outline (the existing BGA rule);
  0.127 mm from the edge outward.
- every escape is a 45 degree hop from the via onto a ball line, then straight out. No other
  angles, no stair steps.
- the two outer rings leave on F.Cu between the pads with no via where possible, to cut the
  via count.
- power and ground vias under the package stay where they are (the bottom-side decoupling
  sits on them).

## state

`gen/u11plan.py` implements the table: it rips the 131 signal nets (keeping the dogbones and
the FPGA breakout) and assigns channels.

First result on the existing via field: 101 of 131 balls get a channel.

| bus | W | N | S | E |
|---|---|---|---|---|
| FMC data | 21 | 2 | 3 | 2 |
| FMC control | 4 | 2 | 3 | 0 |
| FMC address | 7 | 1 | 9 | 0 |
| ULPI | 7 | 0 | 2 | 2 |
| QSPI | 1 | 1 | 4 | 1 |
| RMII | 2 | 1 | 2 | 2 |

The 30 without a channel:

- 13 have no dogbone via and no free cell next to them (neighbours' shifted vias fill all four).
- 17 are blocked by another net's channel or by the power tracks listed above.

## next steps

1. re-fan the signal vias on a regular grid (signal vias only; power and ground stay), solved
   as an assignment so every inner ball gets a cell.
2. take rings 0 and 1 out on F.Cu.
3. move the +3V3_VDDA, VCAP, +3V3_AUD and PG_1V8 tracks out of the channels.
4. assign channels per the table, then route bus by bus from the escape ends: FMC first.
5. compare against `v1_r1` (58 open nets). Keep only if better.
