# BACKPLANE v1_r1

Up: [signalmesh hardware](../../../../docs/index.md). Cards: [MAIN_COMPUTE_BOARD](../../../MAIN_COMPUTE_BOARD/v1_r1/docs/index.md) (slot 0), [AUDIO_BOARD](../../../AUDIO_BOARD/v2_r1/docs/index.md).

Backplane for the signalmesh cards: bus, power and an 8-port Ethernet switch. Schematic and board are generated: `gen/build.py <dir>` writes the
schematic and netlist, `gen/pcb.py gen/out/out.net BACKPLANE.kicad_pcb` builds the board.

## what it is

- 222 x 114 mm, 4 layers: front = bus lines and the VBUS pour, In1 = solid ground, In2 = second set of
  buses (with ground fill), back = ground plane and the Ethernet links.
- Slot connector: DIN 41612 type C, 3 x 32, female. Pinout: [slot standard](../../../../docs/slot.md); what the
  compute card does with each pin: [backplane plan](../../../MAIN_COMPUTE_BOARD/v1_r1/docs/backplane.md).
- Bussed to every slot: +5V, GND, CAN, RS-485, I2C, reset, alert, sync pulse, eight link lines.
- Second set of buses, added 2026-12-28 on In2 (`gen/wirebus.py`, edits the board in place): TDM audio,
  LINK3-7, four trigger lines, console UART, service SPI, JTAG (TCK/TMS bussed, TDI/TDO chained with a
  return from slot 5 to slot 0), a daisy line, and two unpowered rails (BP_VNEG, BP_3V3_AUX). Passive
  copper only. Each bus is one straight lane between two pin rows with a tap per slot.
- Sync clock: 24.576 MHz, one buffered point-to-point line per slot (see Sync clock below).
- 8-port 10/100 Ethernet switch: one uplink jack on the left edge, one port to every slot, two to slot 0
  (see Ethernet below). Placed, not routed yet.
- Per-slot lines, added 2026-12-29 (`gen/expander.py`, edits the board in place): SPI chip select (c26)
  and card present (c29) of every slot go to a TCA9555 I2C expander, U12 at 0x26, left of slot 0. Port 0
  bit n = chip select of slot n, port 1 bit n = present of slot n. Chip selects run on the back in the gaps
  above row 26, present lines on the front in the gaps above row 29.
- VBUS (the bus voltage, 9 to 24 V as fed in) reaches each slot through its own 10 milliohm shunt (2.0 mm feed from the shunt to the six power pins) and INA226 monitor (I2C 0x40-0x45, read by the
  compute card). Slot number is strapped on three address pins.

Heat, supply and crosstalk maps of this board, with a 3D layer viewer: [maps](maps.md).

## power

| rail | source | notes |
|---|---|---|
| bus voltage (VBUS net, called +12V before 2026-12-29) | barrel jack or the two banana sockets (one source), 5 A fuse | passed through to the slots, not regulated here |
| +5V | made here from the bus voltage | drop-in 0.5 A switching module; fit a 1 A or larger part if the cards need more |
| +3V3 | made here from +5V | monitors and bus bias |
| +3V3_SW | made here from the bus voltage | Ethernet switch only: second drop-in 0.5 A module (R-78E3.3-0.5, U9) |

Input current: everything passes through the one 5 A fuse (F1), so the whole system is limited to 5 A,
60 W at 12 V. The barrel jack and the banana sockets are wired together ahead of the fuse with no diode
between them: connect one source only. There is no reverse-polarity protection. The barrel jack is
centre positive. Silkscreen says the same: `VIN 9-24V DC, CENTER +, 5A MAX`, `USE ONE INPUT ONLY`,
`5V TO SLOTS 0.5A TOTAL` at U1, `3V3 ETH SWITCH, NOT ON SLOTS` at U9, and the bus LED is labelled `VIN`.

Bus voltage range: the parts on the backplane (fuse, 35 V bulk capacitor, 5 V module, monitors) take 9 to
24 V. The usable voltage is set by the cards: the compute card needs 12 V, because it passes the rail
straight to the mezzanine's 12 V pins. A system without it can pick another voltage in that range.
No negative rail: a card that needs one generates it. Pins a28 / c28 are left spare.

+3V3_SW load: the switch takes 0.95 W at most (0.29 A, all ports linked at 100 Mb/s), plus about 15 mA for
the LEDs: 0.3 A of the module's 0.5 A, about 0.1 A from a 12 V bus. It is not taken from +5V: an LDO there
would use 0.3 A of that module's 0.5 A and a buck about 0.23 A, and +5V is the cards' rail.

Status LEDs, labelled on the silkscreen: 5V, 3V3, VIN (the bus voltage). The switch has its own PWR LED.

## Ethernet

Unmanaged 8-port 10/100 switch U10: IC Plus IP178G, QFN-68 8x8 mm, PHYs inside, data sheet IP178G-DS-R05.
No firmware and no EEPROM: every strap pin is left at its pulled-up default (auto-negotiation and auto
MDI-X on every port, no VLAN, no priority). 10/100 only, two pairs per port.

| port | goes to | pins, seen from the card | connector nets | switch nets | chip port |
|---|---|---|---|---|---|
| 1 | uplink jack J10 | - | - | SW1_* | 7 |
| 2 | slot 0, first port (MCU) | a7/c7 TX+/-, a9/c9 RX+/- | S0_ETH_* | SW2_* | 6 |
| 3 | slot 0, second port (FPGA) | a11/c11 TX+/-, a13/c13 RX+/- | S0_ETH2_* | SW3_* | 5 |
| 4 | slot 1 | a7/c7 TX+/-, a9/c9 RX+/- | S1_ETH_* | SW4_* | 4 |
| 5 | slot 2 | same | S2_ETH_* | SW5_* | 3 |
| 6 | slot 3 | same | S3_ETH_* | SW6_* | 2 |
| 7 | slot 4 | same | S4_ETH_* | SW7_* | 1 |
| 8 | slot 5 | same | S5_ETH_* | SW8_* | 0 |

- Direction: connector nets are named from the card. A card transmits on a7/c7 (S<n>_ETH_TXP/TXN) and
  receives on a9/c9 (S<n>_ETH_RXP/RXN). The crossover is on the backplane: card TX goes to the switch RX
  pair (SW<p>_RXP/RXN), switch TX (SW<p>_TXP/TXN) goes to card RX.
- Card ports have no magnetics. Each of the four lines has 100 nF in series at the switch (C22-C49, one
  column between the switch and slot 0, ports 2 to 8 from the top). Termination on the switch side is
  inside the chip (50 ohm built in). A card needs a PHY with its own termination and bias, nothing else.
- Uplink: HR911105A jack (magnetics inside), switch pairs straight to jack pins 1/2 (TX) and 3/6 (RX).
  Centre taps joined, 100 nF to ground (C19). Bead FB1 from the centre taps to +3V3_SW is not fitted.
- Supplies: 3.3 V only (+3V3_SW). The chip makes its 1.1 V core rail itself (pin 55, 10 uF C62) and takes
  it back through a bead each for the core (FB2) and the analog pins (FB3). 100 nF at every supply pin.
- Clock: 25 MHz crystal Y1 (20 pF load, 33 pF each side). Reset: 47k / 1 uF. Band gap resistor 6.19k 1%.
  MDIO has a 4.7k pull-up and is otherwise unused; MDC is open.
- LEDs left of the chip, labelled 1 to 8 (link / activity, one per port) and PWR.
- Not in the data sheet, check against the IC Plus reference schematic before ordering: the voltage of
  PLLVCC (pin 11; fed from +3V3_SW through bead FB4 here, move the bead to the 1.1 V rail if it is a core
  pin) and the centre-tap connection of the uplink transformer (ground through 100 nF here).
- The chip's pin numbers and names were taken from the data sheet's pin diagram and tables.

Routing state: the switch block is placed only. Its nets are open (132 connections) and are routed by
hand: SW*, S*_ETH*, +3V3_SW and the local switch nets. Ground stubs and vias of the block and the VBUS feed
of U9 are drawn. Where the uplink pairs cross the +5V / +3V3 lane (y = 85.6 to 96.6) the lane is on the
back, so the pairs can stay on the front. In the capacitor column the four capacitors of a port follow
the pin order round the chip, so the switch side fans out without crossings; on ports 2, 4, 6 and 8 the
switch TX pair comes out above the switch RX pair, the reverse of the connector rows (a7/c7 is above
a9/c9), so those two pairs have to change places on the way to the slot.

## Sync clock

BP_SYNC_CLK on pin a17 of every slot is not bussed: each slot has its own net, BP_SYNC_CLK_S0 to
BP_SYNC_CLK_S5, from one oscillator through a 1:6 buffer (schematic sheet CLK).

- Oscillator X1: 24.576 MHz 3.3 V CMOS, 3.2 x 2.5 mm 4-pad (YXC OT322524.576MJBA4SL, LCSC C2831388),
  enable tied high, 100 nF + 10 nF (C68, C69), 33R series (R28) into the buffer.
- Buffer U11: TI LMK1C1106PWR (LCSC C2868240), 1:6 LVCMOS, TSSOP-14. 1G pulled up by 10k (R29), so the
  outputs are always on. 100 nF on each of the three VDD pins (C70-C72) plus 1 uF (C73).
- Termination: 33R in series at each buffer output (R30-R35, slot 0 to slot 5), source termination. The
  card end is a plain CMOS input with no termination.
- Output to slot: slot 0 Y2, slot 1 Y5, slot 2 Y3, slot 3 Y1, slot 4 Y0, slot 5 Y4 (picked for the layout).
- Supply: +3V3 (the monitor rail), under 30 mA, fed from the +3V3 trunk on the back.
- Layout: block between slot 2 and slot 3. Runs are 0.2 mm on the front over the In1 ground plane, between
  the connector rows, with one short hop on the back per run to cross the reset and alert lines, ending on
  the old a16/a17 lane (y = 95.37). Slots 4 and 5 cross slot 3 (slot 5 also slot 4) between rows 8/9 and 7/8,
  because the Ethernet jumpers in slot 3 block the lower rows.

## mechanics

- Four plated M3 holes (3.2 mm) at the corners, tied to ground.
- Parts above each slot stay outside the connector outline; nothing taller than 1 mm sits beside a slot.

## layout

- Left edge, top to bottom: banana sockets, barrel jack, ETH UPLINK. Sockets and barrel jack share one trunk
  into the fuse. Fuse feeds the VBUS rail along the top and, past the bulk capacitor, the 5 V module.
- 5 V leaves the module downwards, steps left to the lane beside the jack and runs along the bottom to the
  bus. The 3V3 regulator sits on that bottom run; 3V3 goes up to the RS-485 bias and back up the lane to
  the spine at x = 66.5 and the monitor line.
- Switch block between the power entry and slot 0 (the board is 22 mm wider for it): 3V3 module U9 at the
  top, fed straight down from the VBUS rail; switch at x = 72.5, y = 101.5 with its MDI pins facing up,
  right and down; link LEDs to its left; crystal above its top left corner; series capacitors in a column
  at x = 85.3.
- Status LEDs in a row right of the bulk capacitor: 5V, 3V3, VBUS.
- Above each slot: shunt (rail in at the top, slot out at the bottom), INA226 with Kelvin sense tracks to the
  shunt pads, decoupling and bulk capacitors.
- CAN and RS-485 termination (120R behind a solder jumper) at both physical ends of the bus, between the two
  lines of each pair. RS-485 idle bias (390R to 3V3 and to ground) at the left end.
- The monitors' I2C, alert and 3V3 run along the top on the back and come down the right-hand edge to the bus.

## board state

Everything is routed (0 open connections, checked 2026-12-29), including the Ethernet switch block, the sync
clock block, the second set of buses, the slot expander and the C2C ring. No clearance, short or courtyard errors; the
remaining 17 DRC items are silkscreen and text size only.
The C2C ring (`gen/c2c.py`, 2026-12-29) links each slot's send pair (a14/c14) to the receive pair (a16/c16)
of the next slot, slot 5 back to slot 0; nets BP_C2C0 to BP_C2C5. Between slots a pair runs on the front
along the row 15 line with one via per net at each end; the return runs on In2 between rows 16 and 17.
Eight ground stitching vias on the row 15 line were removed for it and the slot 5 clock jumper moved 3.3 mm
right. Pin table and link notes are in the repo's `docs/slot.md`.

Three fiducials (FID1-3) and five rail test pads (TP1 GND, TP2 VBUS, TP3 5V, TP4 3V3, TP5 3V3_SW; 1.5 mm bare
pads on the left side, each labelled) were added 2026-12-29 with `gen/testpoints.py`. Fabrication outputs are in
`fab/` (gerbers, drill, BOM, placement, readiness report), made with the compute board's `gen/fab.py`.
Not yet done: a 3D check of card clearance.

## to decide

| question | options |
|---|---|
| +5V current | 0.5 A module / 1-2 A buck |
