# PCB

## stackup: 8 layers, 1.6 mm (1 oz outer, 0.5 oz inner)

Provisional: JLCPCB does not publish 8-layer stackups on its impedance page. Signal layers keep the
plane spacing the widths below were solved for; the In3 / In4 core is thickened to reach 1.6 mm.
Before ordering, pick the closest JLCPCB 8-layer 1.6 mm stackup and re-solve the widths.

| layer | role | dielectric below |
|---|---|---|
| F.Cu | signal (outer, In1 GND below) | 1080 prepreg 0.0764 mm |
| In1 | GND | core 0.15 mm |
| In2 | signal, main high-speed inner layer (GND above and below) | 7628 prepreg 0.2104 mm |
| In3 | GND | core 0.535 mm |
| In4 | power planes, split by rail | 7628 prepreg 0.2104 mm |
| In5 | signal, plus 1V0 / 1V8 pours under the FPGA (In4 power above, In6 GND below) | core 0.15 mm |
| In6 | GND | 1080 prepreg 0.0764 mm |
| B.Cu | signal (outer, In6 GND above) | |

Both inner signal layers sit between a 0.15 mm core and a 0.2104 mm prepreg, so they share widths.

## layer usage as routed (2026-12-27)

Track length per layer, in mm, by net class. Vias not counted.

| layer | total | Default | SE50 | DDR | DIFF100 | USB90 | PWR | pours on the layer |
|---|---|---|---|---|---|---|---|---|
| F.Cu | 4736 | 2090 | 745 | 308 | 236 | 131 | 1225 | +12V_JACK, VTT_DDR strip |
| In1 | 72 | | | | | | 72 | GND |
| In2 | 3981 | 1481 | 876 | 436 | 326 | 281 | 581 | none |
| In3 | 62 | | | | | | 62 | GND |
| In4 | 18 | | | | | | 18 | +3V3 (two zones), +1V0 core, +1V35 |
| In5 | 3353 | 1461 | 980 | 426 | 75 | 81 | 329 | +1V0 feed and decap, +1V8 decap |
| In6 | 0 | | | | | | | GND |
| B.Cu | 4131 | 1397 | 1479 | 379 | 120 | 16 | 740 | +12V, VTT_DDR |

What this shows:

- there is no assignment of signal groups to layers. Every class is spread over all four
  signal layers in roughly equal shares (F 29 %, In2 25 %, In5 21 %, B 25 %), because the
  autorouter took whichever layer was free.
- In5 is a signal layer and also carries three power pours under the FPGA, so signals and
  rails compete for it exactly where the escape is tightest.
- In2 is the best layer on the board (ground above and below) but only a quarter of the fast
  nets use it. Slow Default nets take more of it than SE50, DDR and pairs together.
- 152 mm of PWR tracks run on the ground and power plane layers (In1, In3, In4). They cut the
  planes and should move to a signal layer or become part of a pour.
- tracks on one layer run in both directions, so a long run on any layer blocks crossings.

A split worth doing if the board is re-routed:

| layer | use |
|---|---|
| F.Cu | BGA escape, short hops, parts-side fanout. No long runs |
| In2 | fast and impedance-controlled nets only: DDR, DIFF100, USB90, FMC, ULPI, RMII, QSPI. Mostly east-west |
| In5 | slow Default nets (config, UART, LEDs, straps, backplane) and what does not fit on In2. Mostly north-south. Keep the 1V0 / 1V8 pours small and local to the FPGA |
| B.Cu | decoupling fanout, power distribution tracks, short hops |

By area rather than by layer, three corridors matter: FPGA to STM32 (FMC, 32 data + address,
x 130 to 152), FPGA to DDR3 (south of the FPGA) and FPGA to the SFPs / FFC (north and west).
Reserving In2 in the first two for their own bus, and keeping unrelated nets out, is what the
current routing lacks: the nets that are still open are mostly ones that have to cross the
FMC corridor.

## open nets (2026-12-28)

31 connections are open. The Ethernet PHY was replaced by a 3-port switch (KSZ8863RLL, U17, with
transformer TR1) on the back side beside J21. The two RJ45 pairs cross the board as coupled pairs on
one inner layer each: RX on In5 (about 190 mm), TX on In2 (about 257 mm, it goes round the bottom of
the board). RMII is complete; TXD1, REF_CLK, CRS_DV, RXD0, RXD1, MDIO, FMC_D4, FMC_D8 and ULPI_STP use In4 for
part of their run (about 168 mm), by decision, on top of the slow nets put there earlier the same day
(392 mm). A full re-route from a planned BGA escape does not do better, see `stm32_escape.md`.

The switch section (U17, TR1 and their passives) was rebuilt by hand the same evening; the steps are
in `gen/ethsec/`. TR1 sits 2.5 mm further south. Both port-2 pairs run on the back layer from the
switch pins to TR1 with no vias; RXP reaches its pad through the gap between the two unused TR1 pads,
so that pair is uncoupled for its last 5 mm. The unfitted termination resistors sit in two rows on
the pair lines. C314, R50 and C110 are on the front side under the switch pins. Each port-1 pair
leaves through one via pair. TR1 to J21 uses one lane per line between the connector pin rows.
Still open:

| group | nets |
|---|---|
| FPGA config and control, STM32 to FPGA | FPGA_PROGRAM_B, FPGA_INIT_B, FPGA_DONE, FPGA_RST_N, FPGA_IRQ1, FPGA_M1, FPGA_PUDC_B, MCU_UART_RX, MCU_UART_TX |
| FMC | FMC_D9 |
| QSPI | QSPI_BK1_IO0, QSPI_BK1_IO1 |
| ULPI (USB PHY) | ULPI_CK, ULPI_NXT, ULPI_D0, ULPI_D2, ULPI_D3 |
| backplane | BP_LINK2 |
| debug / DAC | SWO, STM32_DAC1_OUT1 |
| FFC pair | FFC_D1_P, FFC_D1_N |
| DDR (length-tuned, left alone) | DDR_A4, DDR_A11, DDR_WE_N, DDR_RESET_N |
| power | +3V3, +1V8, +1V35, VTT_DDR |

Almost all of the signal nets have one end at the STM32 BGA.

## impedance

Widths come from a 2D finite-difference field solve of these cross sections, calibrated against
Cohn's exact stripline result.

| class | outer (F/B) | inner (In2/In5) | nets |
|---|---|---|---|
| SE50 | 0.127 mm | 0.127 mm | FMC, ULPI, RMII, QSPI, clocks, I2S |
| DDR | 0.127 mm | 0.127 mm | DDR DQ/DM/addr/cmd |
| DIFF100 | 0.10 / 0.18 gap | 0.09 / 0.125 gap | FFC pairs, GTP, SFP, DDR CK/DQS |
| USB90 | 0.11 / 0.127 gap | 0.11 / 0.106 gap | USB HS and FS |
| PWR | 0.4 mm min | 0.4 mm min | rails |

The inner pair geometry keeps the 0.215 mm pitch the 8-layer routing used, so existing pairs were
narrowed in place (0.115 to 0.09) with no re-routing. New inner pairs can also use 0.10 / 0.15 gap.

Per-layer widths are enforced in `MAIN_COMPUTE_BOARD.kicad_dru`. Under the FPGA and
DDR BGAs the clearance drops to 0.09 mm for escape routing (JLC 8-layer minimum). The
"VITA escape" rule (0.10 mm inside the J20 courtyard) now applies to the FFC connector, whose
0.5 mm pin field needs it as well.

## floorplan

- front panel (left 100 mm edge), top to bottom: barrel jack, SFP0, SFP1, RJ45, USB-A, USB-C.
  Body gaps are 2.75 mm or more. Fronts sit 1.55 mm proud of the edge.
- rear: DIN 41612 type C 3x32, the 19 inch subrack / VME backplane connector
  (IEC 60603-2). Not Eurorack.
- 3 mm card-guide strips along the long edges are keepouts.
- FPGA in the middle with its GTP corner facing the SFPs. DDR3 on the bank-34 side,
  STM32 on the bank-14/15 side, FFC fast port above.
- FFC fast port (J20, Hirose FH12-40S-0.5SH) just north of the FPGA's bank-16 corner,
  centre (85.5, 25.0) mm from the front-top corner, contacts facing the FPGA and the cable
  leaving toward the top edge. Pmod C (J25, SMD vertical socket) is on the top side at
  (103, 12.75) mm, lying along the top edge just above its 33 R resistors (R147-R154,
  y 23.5 mm). The VDDA ferrite FB3 sits on the bottom side under it.
- header field along the bottom edge with pin 1 on the left and silkscreen labels: the
  FPGA JTAG 1x6, BOOT0, MCU UART, PMOD A, PMOD B and the STM32 MIPI-10. The soft-core
  MIPI-10 (J14, top side above the FFC) and UART (J15) sit north of the FPGA.
  The 2x20 MCU breakout (J7) along the DIN was removed on 2026-12-28; that strip is free.
- mounting: four M3 holes near the card corners (front-panel side and DIN side), tied to GND.
- QSPI flash U18 (MX66L2G45GXRI00, 24-ball BGA) sits on the top side just south of the STM32. The four
  data lanes and chip select run south under the STM32 on B.Cu, bend east together and end in vias
  between the flash balls; the clock is on In2. C114 and C115 sit on the back at the supply balls.
- kept-clear routing channels on top: FPGA to SFP (GTP), FPGA to STM32 (FMC),
  FPGA to the FFC (bank 16). FPGA and STM32 decoupling sits on the bottom side.
- power bottom-left, audio in its own bottom-right corner, mirrored L/R.
