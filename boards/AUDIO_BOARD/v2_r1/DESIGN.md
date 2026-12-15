# AUDIO_BOARD v2_r1

Audio chain for the synth, downstream of the compute board. Seeded from v1_r1 (schematics and the 4-cell
panel copied unchanged; `DESIGN_v1.md` and `FX_PANEL_STATUS.md` describe that state).

## what v1 is

One panel of four snap-apart boards: MASTER (output), FILTER, DRIVE (FX_CHAIN), CHORUS. Joined by FFC,
fed from the compute board's DAC over U.FL. Controls go out to a separate control board (see OSC_CTRL).
The panel is placed but unrouted.

## v2 direction

Signal chain: compute board DAC -> FX (drive, chorus) -> filter -> master output.

Each stage is its own card on the backplane:

| card | from v1 sheets | audio in / out | controls it exposes |
|---|---|---|---|
| FX drive | FX_CHAIN, FX_CONTROL | IN L/R, OUT L/R | drive, tone, level, bypass |
| FX chorus | FX_CHORUS, LFO_CLOCK | IN L/R, OUT L/R | rate, depth, mix, bypass |
| filter | MASTER_FILTER, ANALOG_FILTER_CV | IN L/R, OUT L/R | cutoff, resonance, mode, CV amount |
| master out | FRONTEND, OUTPUT_BUF | IN L/R, jacks out (OUT L/R kept for chaining) | volume, mute |

Common to every card:

- Backplane connector (DIN 41612 C): +12V, +5V, GND, CAN, reset, alert, sync, slot address. No -12V on the
  backplane: a card that needs a negative rail makes its own (v1 made -5V with a charge pump).
- Audio is stereo on U.FL: IN L, IN R, OUT L, OUT R on every card. Cards daisy-chain with coax jumpers
  (out of one card to in of the next), so the order of the chain is set by the jumpers. The chain starts
  at the compute board's DAC outputs (J22 left, J24 right).
- One control connector (FFC) to a control board carrying that card's pots, switches and LEDs.
- POWER sheet from v1 is dropped: rails come from the backplane.

## state of the board (v2_r1)

`AUDIO_BOARD.kicad_pcb` is a 203 x 201 mm snap-apart panel of four 100 x 100 mm cards, perforated like v1:
routed slots along both dividing lines, three 6 mm tabs per card edge with 0.6 mm mouse-bite holes on a 1 mm
pitch. The horizontal slot is 1 mm; the vertical one is 3 mm because the master card's connector faces it.

Card orientation: every card has its backplane connector on one edge (the rear when plugged in).
- DRIVE, FILTER, CHORUS: connector on the panel's outer left / right edge, U.FL on the opposite edge.
- MASTER: output jacks (J4, J5, J6) on the outer left edge, backplane connector on the opposite edge, so the
  jacks face the front when the card is in the backplane. Its U.FL are along the top edge.

| card | position | v1 cell moved in | backplane connector | U.FL (in L, in R, out L, out R) |
|---|---|---|---|---|
| DRIVE | top left | FX-A | J101 | J111-J114 |
| FILTER | top right | filter | J102 | J121-J124 |
| MASTER | bottom left | master | J103 | J131-J134 |
| CHORUS | bottom right | FX-B | J104 | J141-J144 |

Each v1 cell's parts and text moved as a block, so the v1 placement inside each card is unchanged (the
circuit still sits in its old 70 mm cell; spreading it over the card is a placement job still to do).
Ground: each card keeps its own ground net (GND, FILT_GND, FXA_GND, FXB_GND). Its pours now cover the whole
card on the front and back, both inner layers are solid ground planes, and the backplane connector's ground
pins and the U.FL shields are on that card's ground. Mounting holes are at the two front corners and just
ahead of the connector.
The backplane connectors and U.FL are on the board only: the schematic still has the v1 power sheet and
inter-board FFCs, so the board is ahead of the schematic. Nothing is routed.
The v1 panel is kept as `AUDIO_BOARD.kicad_pcb.v1_panel`; `gen/panel_strip.py` then `gen/panel_cards.py`
rebuild the v2 panel from it. Outline picture: `export/panel_outline.png`.

Decided: short cards on one panel, stereo U.FL in and out on every card, analog controls over a flat
cable, no microcontroller on the audio cards (power monitoring is on the backplane).

## to decide

| question | options |
|---|---|
| CV | control voltages from the compute board (DAC) / from the control board only |
| rails | each card's own regulation from +12V / +5V; v1 ran on +/-5V made on board |

## next

1. Schematic: add the backplane connector and U.FL per card, drop the v1 power sheet and inter-board FFCs.
2. Route each card.

## schematic work before any placement or routing (v2)

The panel today is the v1 cells dropped onto bigger cards: 0 tracks, 499 open connections, and the parts of
each card still sit in a 70 mm block. Spreading parts and routing is wasted until the schematic below is
done, because it changes which parts are on which card.

| # | change | why |
|---|---|---|
| 1 | Delete the POWER sheet (J1, both LTC660, AP2112). Add one small supply block per card: +12V_BP -> ferrite -> 5 V LDO for the analog +5V; LTC660 from that +5V for -5V, with an RC / ferrite filter after it | v1 took +5V over an FFC; the backplane's +5V comes from a switching module and should not feed op-amps directly. Loads are small: about 10 mA (drive), 30 mA (filter), 35 mA (chorus), 40 mA + headphones (master) per rail |
| 2 | Wire J101-J104 into the schematic (they exist only on the board): +12V_BP, GND, nothing else used | cards are analog; bus pins stay unconnected |
| 3 | Add the four U.FL per card to the schematic and delete the old inter-cell links: J9-J12, J18-J21, J2, J3, J13-J16, J22, J17 and the power pins of J27 / J32 | the FX cards have no audio connectors in the schematic at all today |
| 4 | Move ANALOG_FILTER_CV to the filter card and FX_CONTROL to the drive card | their parts sit on the master cell in v1 |
| 5 | Decide the CV source: v1 uses two SPI DACs (DAC8565) driven from off-board. With analog controls and no MCU, drop the DACs and bring the pot voltages in on each card's control FFC | conflicts with the "analog controls" decision |
| 6 | One ground per card, joined only through the backplane pins. Remove the stray /FX_CHORUS/GND net | nothing ties the four grounds together in v1 |
| 7 | Fix: /FX_CHORUS/VGGB (MN3207 / MN3101 bias) is unconnected; MN3207 on 5 V is marginal (wants 9-10 V): run the chorus BBDs from a 9 V rail made from +12V_BP; LFO_CLOCK sheet is not instantiated | found while surveying v1 |

After that: place each card from scratch (supply block by the connector, signal flow from the IN U.FL to the
OUT U.FL, controls by the FFC), then route on 4 layers with the two inner layers as ground.

## state (2026-12-12, after the v2 rebuild)

The schematic work above is done, generated by `gen/build.py` from `gen/v1_netlist.xml` (four sheets, 311
parts, no net spans two cards). `gen/pcb.py` places the four cards from scratch. The board is routed: 0 open
connections, no clearance or short errors (6 silkscreen warnings where the jacks overhang the edge).

How the routing was made, to repeat it after a schematic or placement change:
1. `gen/build.py <dir>` then `gen/pcb.py` (placement only).
2. Export Specctra DSN from the board, mark In1.Cu / In2.Cu as `(type power)` and delete the `(plane ...)`
   blocks so ground is routed as ordinary tracks, run Freerouting 1.9.0 (`-de in.dsn -do out.ses -mp 30 -da`).
3. Import the SES, refill zones, DRC.

Autorouted, so before fabrication it wants a hand pass: every track is 0.2 mm (widen the supply and ground
runs), ground reaches pads by tracks and vias as well as the pours, and audio paths are not length or
symmetry matched left to right. Still open from the table: item 7's 9 V rail for the chorus delay chips
(left on 5 V as in v1) and the unused pins on the master's control cables.
The v1 sheets and earlier boards are in `v1_schematics/`.

## FX additions (2026-12-12)

| card | chain | controls (0 to 5 V unless noted) | cable |
|---|---|---|---|
| DRIVE | in -> drive -> tremolo -> out | FXA_CV1, FXA_D1 (drive), TREM_RATE, TREM_DEPTH, TREM_EN (logic) | J115, 10 pins |
| CHORUS | in -> chorus -> delay -> reverb -> out | FXB_CV1, FXB_D1, FXB_EN3 (chorus), DLY_TIME, DLY_FB, DLY_MIX, DLY_EN, REV_MIX, REV_EN | J145, 20 pins |

Every effect has its own enable; enables are pulled down, so an unplugged cable is a clean pass-through.
Control inputs are 1k + 100k to ground and work from 0 V. Delay: one PT2399 per channel, about 45 ms at
0 V to 480 ms near 5 V (most of the range is above 4 V: use a log pot). Reverb: Belton BTDR-2H module.
The PT2399s and the reverb run from the backplane +5 V (J104 a30 / c30) through a ferrite, not from the
card's analog regulator. Chorus card: 217 parts on the front, 42 small ones on the back, 0402 passives.

Board: 559 parts, routed, 0 open connections, no clearance or short errors.

Verify before ordering:
- BTDR-2H pinout and footprint: no datasheet found; pins 1-2 supply (which is +5 V is unconfirmed), 3 in,
  4 signal ground, 5-6 out; footprint scaled from KiCad's BTDR-1H
- VCA gains, LFO range and PT2399 external values are estimates and need a bench check
- R323 on the chorus card was turned 180 degrees by hand after routing to close the last connection;
  `gen/pcb.py` does not know this, so a regenerate needs the same fix or a re-route
The state before these additions is in `v1_schematics/v2_before_fx/`.

## two-card version (2026-12-13)

The four cards are consolidated into two 160 x 100 mm cards with the compute card's outline, backplane
connector position (pin a1 12.33 mm from the rear edge, 10.67 mm from the top) and M3 hole pattern
((17.52, 7.02), (137.83, 7.02), (11.02, 93.53), (137.83, 93.33) from the front-top corner), so every card
type stacks on the same standoffs.

| card | contents | parts | connectors |
|---|---|---|---|
| MASTER (J101) | drive, tremolo, master front end, output, jacks | 160 | U.FL IN, SEND, RETURN, OUT (J111-J118); DRIVE CTRL J119; panel J7, J8 |
| FX (J102) | filter, chorus, delay, reverb | 355 | U.FL IN, OUT (J121-J124); FILTER CTRL J125, FX CTRL J126 (20 pins each) |

Chain: MASTER IN -> drive -> tremolo -> SEND ... coax ... FX IN -> filter -> chorus -> delay -> reverb ->
FX OUT ... coax ... MASTER RETURN -> master -> jacks (and LINE on MASTER OUT).

Board state: fully routed, 0 open connections, no clearance or short errors. Routed with the KiCad Routing
Tools plugin (signals 0.2 mm, supply rails 0.4 mm, grounds by tracks and vias onto the inner planes). In1 is
the unbroken ground reference; In2 is ground plus a few slow control lines from the cable connectors.
The control connectors were fanned out from short straight stubs (`gen/tools/fanffc.py`), three boxed-in
pads got hand-laid escapes (`gen/tools/escape.py`), and DLY_EN moved from J126 pin 10 to pin 14.
Known limits: FX -5 V draws about 80 mA from a 100 mA charge pump (a second pump for the chorus half would
relieve it); BTDR-2H pinout unverified; analog values need a bench check.
The four-card version is in `v1_schematics/v2_four_cards/`.

## tiled layout (2026-12-14)

The installed board is the tiled version from `gen/pcb.py`: on FX the left-channel stages run along the top
lane and identical copies of them along the bottom lane, with the shared circuits in the middle; MASTER uses
mirrored left/right halves inside each dual-package tile. Supply spines run on the back along each lane,
long links run as parallel channels on In2. Fully routed, 0 open. Four links were finished by hand after the
generator (BPL, BPR with identical geometry, and MODE_A, which needed escapes at its three ends), so a
regeneration needs them redone. The autorouted two-card board is kept in `v1_schematics/v2_two_cards_autorouted/`.

## master card features (2026-12-14)

Added on MASTER (by `gen/add_master.py` on top of the installed board, FX card untouched):
- output mute: two G6K-2F-Y relays (line L/R, phones L/R) shorting the jack side to ground until about 2 s
  after power-up, released at about 9.9 V on the 12 V bus; MUTE input forces them off
- level meters: LM3915 per channel in bar mode from an OPA1678 peak detector, 10 LEDs, top LED at 4 V peak
- clip LEDs: LM393 window about 0.9 dB below the estimated 4.2 V clip level, 0.4 s stretcher
- mono: (L+R)/2 switched in by a CD4053 ahead of the output stage
- panel pins: MONO on J7 pin 6 (was MODE_SEL), MUTE on J7 pin 4 (was CS_DAC1), 100k pull-downs
- LEDs and relay coils run from the backplane +5 V (J101 a30 / c30) through FB990: up to about 170 mA
- balanced outputs skipped: no room on the front edge, and a DRV134 on +/-5 V clips about 4 dB before the
  unbalanced output
Verify on the bench: mute delay timing, relay coil polarity, the 4.2 V clip estimate.
Title blocks (APM style) on the back of both cards.
