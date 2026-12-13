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

`AUDIO_BOARD.kicad_pcb` is a 201 x 201 mm snap-apart panel of four 100 x 100 mm cards, perforated like v1:
1 mm routed slots along both dividing lines, three 6 mm tabs per card edge, five 0.6 mm mouse-bite holes on
a 1 mm pitch in each tab. The two left-hand cards are turned 180 degrees so every backplane connector sits
on an outer edge of the panel and the U.FL connectors face the middle.

| card | position | v1 cell moved in | backplane connector | U.FL (in L, in R, out L, out R) |
|---|---|---|---|---|
| DRIVE | top left | FX-A | J101 | J111-J114 |
| FILTER | top right | filter | J102 | J121-J124 |
| MASTER | bottom left | master | J103 | J131-J134 |
| CHORUS | bottom right | FX-B | J104 | J141-J144 |

Each v1 cell's parts, pours and text moved as a block, so the v1 placement inside each card is unchanged.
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
