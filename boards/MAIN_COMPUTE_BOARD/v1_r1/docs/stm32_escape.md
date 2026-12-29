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
| QSPI | 6 | flash U18, south of the package (routed 2026-12-29) | S | In5 or B.Cu | flashes are on the bottom, so B.Cu is direct |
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

## state (2026-12-28)

`gen/u11plan.py` implements the table. It rips the signal nets completely, re-fans the vias and
assigns one channel per ball, in three phases: outer two rings out on F.Cu without a via, a
dogbone via for every other ball, then a channel per via.

| | STM32 U11 | FPGA U100 |
|---|---|---|
| signal balls | 131 | 153 |
| escaped | 127 | 119 |
| of those with a via | 68 (old fanout about 113) | 62 |
| not escaped | BP_ALERT_N, STM32_DAC1_OUT1, ULPI_D4, FPGA_PROGRAM_B | 34: kept copper, +1V8 tracks on In1/In3 and B-side caps block the via cells |

The planned escape passes DRC with no shorts, clearance errors 206 to 155, width errors 50 to 33.

## full re-route from the planned escape

Four full runs of the plugin router from the planned ends, on a scratch copy. `v1_r1` has 58 open
nets.

| run | setup | open nets | notes |
|---|---|---|---|
| pa | four bus groups | 87 | 125 shorts from router rescue copper, discarded |
| pb | same, failed nets dropped before merge | 93 | 9 shorts, 260 fewer vias, SE50 on In2 876 to 1508 mm |
| pc | three-phase escape | 103 | 77 open nets had complete escapes at both ends |
| pd | FMC first, then everything else in one run | 94 | 16 shorts |

None beats the current board. The escape is not the limit any more: nets with a clean exit at both
ends still fail between the two BGAs. Nothing from these runs is installed and `v1_r1_split/` is
still a plain copy of `v1_r1`.

## fifth routing layer experiment

Open nets of the current board routed one at a time, DRC-gated, with In4 (the power plane layer)
allowed for signals:

| | open connections | nets closed | signal copper on In4 |
|---|---|---|---|
| four layers | 62 to 58 | 3 (VBUS_HS, STM32_DAC1_OUT1, FPGA_PROGRAM_B) | 0 |
| In4 allowed | 62 to 46 | 15 | 415 mm, 13 of the 15 nets |

So the board is short of routing capacity, not of escapes.

Installed 2026-12-28: the slow nets only (config, backplane, MDIO, VDDA, VCAP) on In4, 392 mm,
smoothed with `SMOOTH_NOZONE=In4.Cu gen/smooth.py`. FMC_D4, FMC_D8 and ULPI_DIR also routed on In4
in the experiment but were left out as fast nets. Board is at 48 open nets, one connection each (was 58 nets, 62 connections).

## options for the rest

1. hand-route the remaining nets using the planned escape as the starting point.
2. change the stackup to ten layers for two more signal layers.

## re-route with the in-house maze router (2026-12-28)

The planned escape (`gen/u11plan.py`) was applied to a scratch copy of the board and all 169 lifted
connections were routed one at a time on F, In2, In5, B and In4, each kept only if the whole-board DRC
stayed clean. 103 closed and 66 did not, leaving 77 open against 31 on the installed board, so the
result was not installed. The nets that fail are the same kind as before: the last ones into the
STM32 ball field find no via site.

## where the limit really is (measured 2026-12-28, late)

- the corridor between the two BGAs is mostly empty: at x = 142 it carries 12 tracks on F.Cu, 17 on
  In2, 3 on In4, 19 on In5 and 29 on B.Cu over about 30 mm of height, where roughly 100 per layer
  would fit. The earlier line "the board is short of routing capacity" is wrong for the corridor.
- 73 signal vias sit inside the corridor: nets change layer there because they were routed one at a
  time, not because they have to.
- with the planned escape the STM32 side works: 122 of 125 signal balls get a channel (not
  BP_ALERT_N, ULPI_D4, FPGA_PROGRAM_B).
- the FPGA side does not: 22 of the 71 STM32-facing nets get no channel out of U100 (FMC_D1, D4, D7,
  D8, D16-D18, D24, D28-D30, FMC_A0, A13, A16, A17, FMC_NBL1, NBL2, FPGA_CCLK, PROGRAM_B, RST_N, DONE,
  INIT_B). Their via cells are blocked by kept copper, +1V8 tracks and bottom-side capacitors.

So the next step is the FPGA end: clear those cells or move those nets to FPGA balls that can leave,
then lay the bus as ordered lanes end to end.

## ordered bus ends and lanes (2026-12-28, night)

Method (`gen/bus/`): planned STM32 escape, FPGA-bound nets that left north, south or east moved to a
ball-line channel under the package where one was free (17 nets, 12 of them on In4), then an FPGA-side plan
that gives every net a ball and a straight channel to the east edge in the same top-to-bottom order as
it arrives from the STM32. 41 FPGA balls change net (4 onto unused balls); D0-D15, FMC_CLK and the config
pins stay. Nets in bold are laid across the corridor as one straight lane with a single 45 degree jog.

| layer | nets | order, top to bottom at both package edges |
|---|---|---|
| F.Cu | 6 | A10, A11, **D4**, D10, **D16**, **D13** |
| In2.Cu | 12 | A1, **D31**, **NBL0**, **A6**, **A8**, **D7**, **D3**, **D1**, **D20**, MCU_UART_RX, A15, D27 |
| In5.Cu | 5 | A3, A7, **A9**, **NE1**, D12 |
| B.Cu | 5 | A5, **FPGA_RST_N**, **D18**, **D17**, **D14** |
| In4.Cu | 11 | A2, D28, D29, NBL1, A0, A4, MCU_UART_TX, A14, FPGA_IRQ1, FPGA_IRQ0, D21 |

Not in a bundle (own channel at the FPGA, need a via): FMC_D0, FMC_D2, FPGA_DONE, FPGA_CSI_B, FMC_D15, FMC_D8, FMC_D11, FPGA_RDWR_B, FMC_D9, FMC_CLK, FMC_D5, FMC_NBL2, FMC_NBL3, FMC_D30, FMC_D19, FMC_A16, FMC_A18, FMC_A17, FMC_A13, FMC_A12, FMC_D22, FMC_D23.
No FPGA channel planned: FPGA_CCLK, FMC_D6, FPGA_PROGRAM_B, FPGA_INIT_B, FMC_D24, FMC_D25, FMC_D26, FMC_NOE, FMC_NWE, FMC_NWAIT.

Result: escapes and lanes pass DRC with no new errors (165 open). Filling in the rest one connection at a
time with the maze router, DRC-gated, ended at 80 open against 31 on the installed board, so nothing was
installed. Both states are kept for hand routing with the multi-trace tool:
`checkpoints/busprep_1228_lanes.kicad_pcb` (clean ends and lanes only) and
`checkpoints/busprep_1228_routed.kicad_pcb` (plus the maze routes). Their FPGA ball assignment differs from
the schematic: `gen/bus/fpga_balls.json` has the list.
