# audio card template

Starting point for every audio card: 100 x 100 mm (3U high, short depth), rear edge on the right.

- J1: backplane connector, same position from the top and rear edges as on the compute card, with the
  backplane nets already assigned (+12V, -12V, +5V, GND, CAN, reset, alert, sync, link lines).
- J2 / J3: audio in, left / right. J4 / J5: audio out, left / right. All U.FL, at the front edge.
- H1-H4: M3 holes.

Board only, no schematic yet. Copy it per card, then add the card's circuit and its control connector.
