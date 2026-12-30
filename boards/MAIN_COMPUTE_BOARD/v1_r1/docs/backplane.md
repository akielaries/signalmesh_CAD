# backplane plan (DIN 41612 type C, 3 x 32, J21)

What the rear connector carries today, what is reserved, and what would be needed for the faster links.
The connector is good to a few hundred megabits per pair with a ground pin beside each signal; rows b4-b30
(even) are ground, so every a/c pin in those rows has a ground neighbour.

## fitted now

| pins | net | driven by | use |
|---|---|---|---|
| a1, b1, c1, a2, b2, c2 | +12V | backplane or barrel jack | card power (one source at a time). The backplane itself takes 9-24 V; this card needs 12 V |
| a3/b3/c3, a32/b32/c32, even b rows | GND | | return |
| a30, c30 | +5V | backplane | other cards only, not used here |
| c5, c6 | BP_CANH, BP_CANL | STM32 FDCAN1 through SN65HVD230 | control bus, 120R by solder jumper JP1 |
| a15 | BP_RESET_N | STM32 PK5, open drain, 10k pull-up | reset every card |
| c15 | BP_ALERT_N | STM32 PG10 (EXTI10), 10k pull-up | any card pulls low to flag an event |
| a17 | BP_SYNC_CLK | backplane 24.576 MHz oscillator, own buffered line per slot; FPGA input L19 (bank 15, L14P SRCC) | shared reference clock (512 x 48 kHz) |
| c17 | BP_SYNC | FPGA N20 | sync pulse / frame marker (PPS, start of frame) |
| a19, c19, a21 | BP_LINK0-2 | FPGA K14, K13, L13 | general link lines: with BP_SYNC_CLK as the clock they make a 50-100 Mb/s source-synchronous link between FPGA cards |
| a23, c23 | BP_RS485_A, BP_RS485_B | FPGA through MAX3485 (U201) | half-duplex RS-485, multi-drop; the STM32 reaches it through its UART link to the FPGA |
| a25, c25 | I2C1 SDA, SCL | STM32 I2C1 | slot power monitors (INA226) on the backplane, 0x40-0x45, and the slot expander (TCA9555, 0x26: chip selects and card present) |
| a27, c27, a29 | slot address bits 0-2 | read on TCA9535 P14-P16, 10k pull-ups | the backplane grounds the 0 bits; slot 0 reads 000 |

BP_SYNC_CLK is an input on every card: the backplane has a 24.576 MHz oscillator and a 1:6 buffer with
a series-terminated line to each slot. Bring it in on the P side of an MRCC / SRCC pair (this card: L19).
BP_SYNC stays driven by this card, timed from the shared clock.

## Ethernet (10/100, through the backplane switch)

The backplane carries an unmanaged 8-port 10/100 switch (IP178G). Every slot has one port on the same
pins; slot 0 has a second one. Port 1 of the switch is the uplink RJ45 on the backplane's left edge.
Details and the port table: `BACKPLANE/v1_r1/docs/README.md`.

Pin names are from the card's point of view; the backplane does the crossover.

| pins (P/N) | card side | backplane net (slot n) | slots | switch port |
|---|---|---|---|---|
| a7/c7 | TX+/- (card transmits) | Sn_ETH_TXP/TXN | all | slot 0: 2, slots 1-5: 4-8 |
| a9/c9 | RX+/- (card receives) | Sn_ETH_RXP/RXN | all | same |
| a11/c11 | second port TX+/- | S0_ETH2_TXP/TXN | slot 0 only | 3 |
| a13/c13 | second port RX+/- | S0_ETH2_RXP/RXN | slot 0 only | 3 |

- No magnetics anywhere on these links. The backplane has 100 nF in series in every line, at the switch;
  the switch terminates its own end. A card needs a 10/100 PHY with its normal termination and bias on
  the card and nothing after it: no transformer, no second set of capacitors.
- 10/100 only (two pairs per port). The switch does auto-negotiation and auto MDI-X.
- On this card the first port (a7-c9) is meant for the STM32 port (LAN8742A) and the second (a11-c13) for
  the FPGA port. Neither is driven yet: no LAN switch to share the STM32 PHY with the front RJ45 and no
  second PHY are fitted.
- Slots 1-5 leave a11/c11, a13/c13 unconnected.
- All four pairs of slot 0 are used, so gigabit is not possible on these pins.

## reserved, not fitted

Leave these pins free on every card and on the backplane so they can be added without a new pinout.

| pins | reserved for | notes |
|---|---|---|
| see the [slot standard](../../../../docs/slot.md) | second set of buses | wired on the backplane since 2026-12-28 (TDM audio, LINK3-7, triggers, console UART, SPI, JTAG, daisy line, VNEG and 3V3 aux rails). This card connects none of them yet: J21 leaves those pins open |
| c29 | card present | GND | tied to ground on this card so the backplane expander reads the slot as fitted |

## what a second (backplane) Ethernet port takes

The existing port is the STM32's: its one MAC, RMII to the LAN8742A (100 Mb/s only), out through the RJ45.
A backplane port is a second, independent port and has to hang off the FPGA:

- MAC in the FPGA fabric (Xilinx tri-mode MAC or an open core). The second backplane port has two pairs
  and ends at a 10/100 switch, so the link is 10/100 only.
- PHY: RTL8211F (RGMII, 10/100/1000, 3V3 I/O, 25 MHz crystal) or KSZ9031RNX, forced to 100 Mb/s over MDIO.
  A 10/100 RMII PHY (LAN8742A) would also do and needs fewer pins.
- 15 FPGA pins: RGMII TXD0-3, TX_CTL, TXC, RXD0-3, RX_CTL, RXC (125 MHz), MDC, MDIO, reset. RXC must land
  on a clock-capable pin. The free 3V3 balls are in bank 15; count them in [pinout](pinout.md) before
  committing, since the port would take most of what is left there.
- No magnetics: the PHY pairs go to a11/c11 (TX) and a13/c13 (RX) directly, with the PHY's usual
  termination on the card. The series capacitors are on the backplane.
- About 20 parts (PHY, crystal, bias and strap resistors, decoupling).

Not added yet: the FPGA's east side is one of the two areas where routing is blocked, and twelve 125 MHz
RGMII lines would have to leave through it. Decide after the open routing there is closed.

## transceiver lanes

The XC7A100T-FGG484 has four GTP lanes (0.5 to 6.25 Gb/s in this package); three are in use:

| lane | goes to |
|---|---|
| 0 | SFP0 |
| 1 | SFP1 |
| 2 | backplane C2C ring: TX to J21 a14/c14, RX from a16/c16 (since 2026-12-29) |
| 3 | not connected (RX to GND per UG482) |

### C2C on lane 2

| net | from | to | layer | length |
|---|---|---|---|---|
| GTP2_TX_P / N | U100 B6 / A6 | C207 / C208 (100 nF, 0201, back side by J21) | In2 | 107.5 / 107.7 mm |
| BP_C2C_TX_P / N | C207 / C208 | J21 a14 / c14 | B | 6.7 / 1.8 mm |
| GTP2_RX_P / N | U100 B10 / A10 | C209 / C210 | In5 | 81.5 / 82.0 mm |
| BP_C2C_RX_P / N | C209 / C210 | J21 a16 / c16 | B | 6.7 / 1.7 mm |

- Both directions are AC coupled on this card. The receive termination is inside the GTP (no 100R on the board).
- Pairs are 0.09 mm tracks with a 0.15 mm gap (the same as the SFP lanes on inner layers), routed by
  `gen/c2c_route.py` with the coupled-pair search in `gen/pairlib.py`.
- The last 5 mm to row a is not coupled: the P line has to pass the b and c pins to reach it.
- Run this lane slow. The DIN 41612 connector and the backplane pairs are not impedance controlled, so plan
  on 625 Mb/s to 1.25 Gb/s (Aurora 8b/10b, one lane) and treat anything faster as an experiment. Lane 2
  shares the two quad PLLs with the SFP lanes: with the 125 MHz reference the usual rates (1.25, 2.5, 3.125,
  5, 6.25 Gb/s) all come from the same PLL settings family, so pick the C2C rate together with the SFP rates.
- Use the SFP cages (direct-attach copper cable or fibre) for card-to-card links above that.
- The BP_LINK lines stay as the slow link that does not need a transceiver.
