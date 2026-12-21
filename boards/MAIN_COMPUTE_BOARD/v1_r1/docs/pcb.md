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
| In5 | signal (In4 power above, In6 GND below) | core 0.15 mm |
| In6 | GND | 1080 prepreg 0.0764 mm |
| B.Cu | signal (outer, In6 GND above) | |

Both inner signal layers sit between a 0.15 mm core and a 0.2104 mm prepreg, so they share widths.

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
  leaving toward the top edge. Pmod C (J25, SMD vertical socket) is on the bottom side at
  (110, 16) mm: the front edge is full and the only top-side spot clear of copper is in
  front of the FFC opening. Its 33 R resistors (R147-R154) are on top at y 23.5 mm.
- header field along the bottom edge, three aligned rows with pin 1 on the left and
  silkscreen labels: row a has the FPGA JTAG 1x6, MCU SWD 1x6 and BOOT0; row b has the
  Xilinx JTAG 2x7, MCU UART and SC UART; row c has PMOD A, PMOD B and the two MIPI-10s
  side by side. The 2x20 MCU breakout runs along the DIN.
- mounting: four M3 holes near the card corners (front-panel side and DIN side), tied to GND.
- QSPI flashes (2x W25Q01JVZEIQ, WSON-8) sit on the bottom side inside the STM32 outline,
  between its QUADSPI pins.
- kept-clear routing channels on top: FPGA to SFP (GTP), FPGA to STM32 (FMC),
  FPGA to the FFC (bank 16). FPGA and STM32 decoupling sits on the bottom side.
- power bottom-left, audio in its own bottom-right corner, mirrored L/R.
