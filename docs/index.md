# signalmesh hardware

A card system: one backplane, one slot standard, and cards that plug into it. The pages are arranged the
same way, top down.

```mermaid
flowchart TD
  SYS[signalmesh system] --> BP[BACKPLANE: power, buses, Ethernet switch]
  BP --> SLOT[slot standard: one pinout for every slot]
  SLOT --> S0[slot 0: MAIN_COMPUTE_BOARD]
  SLOT --> S15[slots 1-5: AUDIO_BOARD cards, future cards]
  S0 --> OSC[OSC_CTRL front panel]
  S15 --> ACT[AUDIO_CTRL front panel]
  SYS --> APM[APM: stand-alone board]
```

## levels

| level | what | docs |
|---|---|---|
| system | how the pieces fit, card format | this page, [system notes](../boards/MAIN_COMPUTE_BOARD/v1_r1/docs/system.md) |
| backplane | power entry, buses, Ethernet switch, sync clock, six slots | [BACKPLANE v1_r1](../boards/BACKPLANE/v1_r1/docs/README.md) |
| slot standard | the pinout every slot and every card shares | [slot standard](slot.md) |
| cards | boards that plug into a slot | [MAIN_COMPUTE_BOARD v1_r1](../boards/MAIN_COMPUTE_BOARD/v1_r1/docs/index.md) (slot 0), [AUDIO_BOARD v2_r1](../boards/AUDIO_BOARD/v2_r1/docs/index.md) |
| panels | control boards cabled to a card, not on the backplane | [OSC_CTRL v1_r1](../boards/OSC_CTRL/v1_r1/docs/index.md), [AUDIO_CTRL v1_r1](../boards/AUDIO_CTRL/v1_r1/docs/index.md) |
| stand-alone | not part of the card system | [APM v7_r1](../boards/APM/v7_r1/docs/index.md) |

## making a new card

1. Start from the [slot standard](slot.md): power pins, ground pins and the buses you need.
2. Leave every pin you do not use unconnected. Free and proposed pins must not be tied to anything.
3. Take 12 V class power from the bus voltage pins and budget against the backplane fuse (5 A for the whole
   system) and the shared 0.5 A of +5V.
4. Add a page for the card under `boards/<BOARD>/<vN_rM>/docs/index.md`; it is published with the renders.

## how these pages are built

Markdown under `docs/` (this level) and under `boards/<BOARD>/<vN_rM>/docs/` (one board) is converted by
`tools/mddoc.py` and published by the render workflow. A board's `index.md` (or `README.md`) is the page its
card in the gallery links to. The slot picture and pin table come from `docs/slot_pins.csv` through
`tools/slotpins.py`.
