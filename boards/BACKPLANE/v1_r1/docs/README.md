# BACKPLANE v1_r1

Passive backplane for the signalmesh cards. Schematic and board are generated: `gen/build.py <dir>` writes the
schematic and netlist, `gen/pcb.py gen/out/out.net BACKPLANE.kicad_pcb` builds the board.

## what it is

- 202 x 130 mm, 2 layers: every track is on the front, the back is a solid ground plane; six identical slots on a 25.4 mm pitch (SLOT0 is the compute / master slot).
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

- 18 plated M3 holes (3.2 mm) tied to ground: four corners, and a row of seven along the top and the bottom edge,
  centred between the slots. The rows are for card guides, rails or standoffs.
- Card guides: 3U Eurocard guides (100 mm card height) screw or clip to rails above and below the slots.

## board state

Routed: all slot-to-slot buses, the +12V rail and each slot's feed, ground pours on both sides.
Open: about 108 short local connections (monitors, termination, regulator, LEDs).
Bus termination: 120R for CAN and RS-485 at both ends, each behind a solder jumper.

## to decide

| question | options |
|---|---|
| +5V current | 0.5 A module / 1-2 A buck |
| Ethernet pairs | route the reserved pairs slot to slot / star to a switch slot / leave unrouted |
