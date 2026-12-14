# BACKPLANE v1_r1

Passive backplane for the signalmesh cards. Schematic and board are generated: `gen/build.py <dir>` writes the
schematic and netlist, `gen/pcb.py gen/out/out.net BACKPLANE.kicad_pcb` builds the board.

## what it is

- 200 x 114 mm, 2 layers: tracks on the front, the back is a ground plane (apart from four thin monitor lines
  along the top edge and four short power hops under the Ethernet pairs); six identical slots on a 26.6 mm pitch (1.6 mm cards on 25 mm M3 standoffs) (SLOT0 is the compute / master slot).
- Slot connector: DIN 41612 type C, 3 x 32, female. Pinout: `MAIN_COMPUTE_BOARD/v1_r1/docs/backplane.md`.
- Bussed to every slot: +5V, GND, CAN, RS-485, I2C, reset, alert, sync clock, sync pulse, three link lines.
- Two RJ45 jacks on the left edge, wired only to slot 0 (see Ethernet below).
- +12V reaches each slot through its own 10 milliohm shunt and INA226 monitor (I2C 0x40-0x45, read by the
  compute card). Slot number is strapped on three address pins.

## power

| rail | source | notes |
|---|---|---|
| bus voltage (+12V net) | barrel jack or the two banana sockets (one source), 5 A fuse | passed through to the slots, not regulated here |
| +5V | made here from the bus voltage | drop-in 0.5 A switching module; fit a 1 A or larger part if the cards need more |
| +3V3 | made here from +5V | monitors, bus bias and the Ethernet centre taps |

Bus voltage range: the parts on the backplane (fuse, 35 V bulk capacitor, 5 V module, monitors) take 9 to
24 V. The usable voltage is set by the cards: the compute card needs 12 V, because it passes the rail
straight to the mezzanine's 12 V pins. A system without it can pick another voltage in that range.
No negative rail: a card that needs one generates it. Pins a28 / c28 are left spare.

Status LEDs, labelled on the silkscreen: 12V, 5V, 3V3.

## Ethernet

Two HR911105A jacks (magnetics inside), J10 "ETH A MCU" and J11 "ETH B FPGA", openings over the left edge.
Each goes straight to slot 0 and nowhere else; on slots 1-5 the same pins are unconnected.

| port | jack pin 1 TD+ | pin 2 TD- | pin 3 RD+ | pin 6 RD- | nets |
|---|---|---|---|---|---|
| A | a7 | c7 | a9 | c9 | ETHA_TXP/TXN/RXP/RXN |
| B | a11 | c11 | a13 | c13 | ETHB_TXP/TXN/RXP/RXN |

- Centre taps (pins 4, 5) of each jack: joined, 100 nF to ground at the jack, 0805 bead to +3V3 (FB1/C19, FB2/C20).
- Pin 8 and the shield go to ground. Jack LEDs (pins 9-12) are not connected.
- Pairs: front layer, 0.7 mm tracks with a 0.2 mm gap (about 100 ohm over the back plane), 0.65 mm between
  pairs. They neck to 0.3 mm for the last 3.6 mm at the slot: P lands on the a pin, N runs through the gap
  below that pin row to the c pin. N is about 6 mm longer there; P makes it up at the jack (TX: up and over
  pin 2, RX: down to the level of pin 6). Lengths: A 52 / 54 mm, B 66 / 68 mm (TX / RX), P to N within 1.0 mm.
- +5V and +3V3 run in a lane beside the jack pins and hop to the back under each jack's two pairs
  (11 mm and 13 mm, one via at each end). The pairs never change layer.

## mechanics

- Four plated M3 holes (3.2 mm) at the corners, tied to ground.
- Parts above each slot stay outside the connector outline; nothing taller than 1 mm sits beside a slot.

## layout

- Left edge, top to bottom: banana sockets, barrel jack, ETH A, ETH B. Sockets and barrel jack share one trunk
  into the fuse. Fuse feeds the +12V rail along the top and, past the bulk capacitor, the 5 V module.
- 5 V leaves the module downwards, steps left to the lane beside the jacks and runs along the bottom to the
  bus. The 3V3 regulator sits on that bottom run; 3V3 goes up to the RS-485 bias and back up the lane (past
  both beads) to the spine at x = 66.5 and the monitor line.
- Status LEDs in a row right of the bulk capacitor: 5V, 3V3, 12V.
- Above each slot: shunt (rail in at the top, slot out at the bottom), INA226 with Kelvin sense tracks to the
  shunt pads, decoupling and bulk capacitors.
- CAN and RS-485 termination (120R behind a solder jumper) at both physical ends of the bus, between the two
  lines of each pair. RS-485 idle bias (390R to 3V3 and to ground) at the left end.
- The monitors' I2C, alert and 3V3 run along the top on the back and come down the right-hand edge to the bus.

## board state

Fully routed: 0 open connections, no clearance or short errors. Remaining DRC items are silkscreen only.
Not yet done: a 3D check of card clearance, test points, fiducials and assembly outputs.

## to decide

| question | options |
|---|---|
| +5V current | 0.5 A module / 1-2 A buck |
