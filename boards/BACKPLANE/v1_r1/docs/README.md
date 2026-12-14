# BACKPLANE v1_r1

Passive backplane for the signalmesh cards. Schematic and board are generated: `gen/build.py <dir>` writes the
schematic and netlist, `gen/pcb.py gen/out/out.net BACKPLANE.kicad_pcb` builds the board.

## what it is

- 200 x 114 mm, 2 layers: tracks on the front, the back is a ground plane (apart from four thin monitor lines
  along the top edge); six identical slots on a 26.6 mm pitch (1.6 mm cards on 25 mm M3 standoffs) (SLOT0 is the compute / master slot).
- Slot connector: DIN 41612 type C, 3 x 32, female. Pinout: `MAIN_COMPUTE_BOARD/v1_r1/docs/backplane.md`.
- Bussed to every slot: +5V, GND, CAN, RS-485, I2C, reset, alert, sync clock, sync pulse, three link lines.
- +12V reaches each slot through its own 10 milliohm shunt and INA226 monitor (I2C 0x40-0x45, read by the
  compute card). Slot number is strapped on three address pins.

## power

| rail | source | notes |
|---|---|---|
| bus voltage (+12V net) | barrel jack or the two banana sockets (one source), 5 A fuse | passed through to the slots, not regulated here |
| +5V | made here from the bus voltage | drop-in 0.5 A switching module; fit a 1 A or larger part if the cards need more |
| +3V3 | made here from +5V | only for the monitors and bus bias |

Bus voltage range: the parts on the backplane (fuse, 35 V bulk capacitor, 5 V module, monitors) take 9 to
24 V. The usable voltage is set by the cards: the compute card needs 12 V, because it passes the rail
straight to the mezzanine's 12 V pins. A system without it can pick another voltage in that range.
No negative rail: a card that needs one generates it. Pins a28 / c28 are left spare.

Status LEDs, labelled on the silkscreen: 12V, 5V, 3V3.

## mechanics

- Four plated M3 holes (3.2 mm) at the corners, tied to ground.
- Parts above each slot stay outside the connector outline; nothing taller than 1 mm sits beside a slot.

## layout

- Left edge: banana sockets and barrel jack, one trunk into the fuse. Fuse feeds the +12V rail along the top
  and, past the bulk capacitor, the 5 V module. 5 V runs down a trunk to the bus; the 3V3 regulator sits on it.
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
| Ethernet pairs | route the reserved pairs slot to slot / star to a switch slot / leave unrouted |
