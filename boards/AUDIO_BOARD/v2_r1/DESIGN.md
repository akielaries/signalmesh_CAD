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

- Backplane connector (DIN 41612 C): +12V, -12V, +5V, GND, CAN, reset, alert, sync, slot address.
- Audio is stereo on U.FL: IN L, IN R, OUT L, OUT R on every card. Cards daisy-chain with coax jumpers
  (out of one card to in of the next), so the order of the chain is set by the jumpers. The chain starts
  at the compute board's DAC outputs (J22 left, J24 right).
- One control connector (FFC) to a control board carrying that card's pots, switches and LEDs.
- POWER sheet from v1 is dropped: rails come from the backplane.

## to decide

| question | options |
|---|---|
| card size | full Eurocard 100 x 160 / short card 100 x 100 (cheapest JLCPCB size class) |
| one card per stage, or combined | 4 cards / 2 cards (FX + filter, master) / keep the single panel |
| controls | analog pots wired through the FFC / small MCU per card reporting over CAN |
| CV | control voltages from the compute board (DAC) / from the control board only |

## next

1. Pick card size and how many cards.
2. Split the v1 schematic into one project per card (or one project with a panel, as v1).
3. Replace the v1 power sheet and inter-board FFCs with the backplane connector.
