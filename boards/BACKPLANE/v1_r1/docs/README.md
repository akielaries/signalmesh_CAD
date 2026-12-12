# BACKPLANE v1_r1

Passive backplane for the signalmesh cards. Skeleton only: empty schematic and board, decisions below.

## fixed

- Card format: 3U Eurocard, 100 mm high. Slot connector: DIN 41612 type C, 3 x 32, female on the backplane.
- Every slot has the same pinout, so any card fits any slot. Pinout is defined by the compute card:
  `MAIN_COMPUTE_BOARD/v1_r1/docs/backplane.md`.
- Bussed to every slot: +12V, -12V, +5V, GND, CAN H/L, BP_RESET_N, BP_ALERT_N, BP_SYNC_CLK, BP_SYNC,
  BP_LINK0-2.
- Per slot: slot address SA0-SA3 strapped to GND / open (slot number), card-present pin.
- Audio is not on the backplane: cards chain it card to card over U.FL coax.

## to decide

| question | options | leaning |
|---|---|---|
| slot count | 5 (compute + 4 audio) / 6 / 8 | 6: one spare |
| slot pitch | 4 HP (20.32 mm) / 5 HP (25.4 mm) | 5 HP: room for tall parts and coax |
| power entry | barrel jack on the backplane / screw terminal / from the compute card | on the backplane, fused |
| -12V and +5V | generated on the backplane / supplied externally | on the backplane from +12V |
| CAN termination | 120R at both ends of the backplane | yes, fitted on the backplane, not on cards |
| Ethernet pairs | route the reserved pairs slot to slot / star to a switch slot | leave unrouted in v1 |
| BP_LINK topology | bussed to all slots / compute slot to each slot | bussed |

## next

1. Schematic: N x DIN 41612 female, power entry, -12V / +5V supplies, CAN termination, slot straps.
2. Board: 2 layers is enough (power, CAN and a few slow lines).
