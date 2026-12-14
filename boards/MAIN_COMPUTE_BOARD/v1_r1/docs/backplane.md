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
| a17 | BP_SYNC_CLK | FPGA M20 (bank 15, 3V3) | shared reference clock, e.g. 10 MHz or the sample clock |
| c17 | BP_SYNC | FPGA N20 | sync pulse / frame marker (PPS, start of frame) |
| a19, c19, a21 | BP_LINK0-2 | FPGA K14, K13, L13 | general link lines: with BP_SYNC_CLK as the clock they make a 50-100 Mb/s source-synchronous link between FPGA cards |
| a23, c23 | BP_RS485_A, BP_RS485_B | FPGA through MAX3485 (U201) | half-duplex RS-485, multi-drop; the STM32 reaches it through its UART link to the FPGA |
| a25, c25 | I2C1 SDA, SCL | STM32 I2C1 | slot power monitors (INA226) on the backplane, 0x40-0x45 |
| a27, c27, a29 | slot address bits 0-2 | read on TCA9535 P14-P16, 10k pull-ups | the backplane grounds the 0 bits; slot 0 reads 000 |

BP_SYNC_CLK is an output on this card (the compute card is the time master). M20 is not a clock-capable
input pin, so a card that receives the clock should bring it in on an MRCC / SRCC pin.

## Ethernet (two 10/100 ports)

Slot 0 only. The backplane takes these eight pins straight to two RJ45 jacks with magnetics (HR911105A) on
its left edge; they are not bussed, and slots 1-5 leave them unconnected.

| pins (P/N) | net | jack | use |
|---|---|---|---|
| a7/c7 | ETHA_TXP/TXN | ETH A, pins 1/2 | port A transmit |
| a9/c9 | ETHA_RXP/RXN | ETH A, pins 3/6 | port A receive |
| a11/c11 | ETHB_TXP/TXN | ETH B, pins 1/2 | port B transmit |
| a13/c13 | ETHB_RXP/RXN | ETH B, pins 3/6 | port B receive |

- Port A is a copy of the STM32 port (LAN8742A): an analog LAN switch on the compute card selects the front
  RJ45 or the backplane.
- Port B is the FPGA port. It needs its own PHY (see below).
- Neither port is driven by the compute card yet: no LAN switch and no second PHY are fitted.
- The pairs are PHY side, DC coupled to the jack magnetics. The backplane feeds the centre taps from +3V3
  through a bead.
- All four pairs are used, so gigabit is no longer possible on these pins.

## reserved, not fitted

Leave these pins free on every card and on the backplane so they can be added without a new pinout.

| pins | reserved for | notes |
|---|---|---|
| c21, a28, c28, c29, a31, c31 | spare | a28 / c28 were -12 V: dropped, a card that needs a negative rail makes its own |

## what a second (backplane) Ethernet port takes

The existing port is the STM32's: its one MAC, RMII to the LAN8742A (100 Mb/s only), out through the RJ45.
A backplane port is a second, independent port and has to hang off the FPGA:

- MAC in the FPGA fabric (Xilinx tri-mode MAC or an open core). The backplane port B has two pairs, so the
  link is 10/100 only.
- PHY: RTL8211F (RGMII, 10/100/1000, 3V3 I/O, 25 MHz crystal) or KSZ9031RNX, forced to 100 Mb/s over MDIO.
  A 10/100 RMII PHY (LAN8742A) would also do and needs fewer pins.
- 15 FPGA pins: RGMII TXD0-3, TX_CTL, TXC, RXD0-3, RX_CTL, RXC (125 MHz), MDC, MDIO, reset. RXC must land
  on a clock-capable pin. The free 3V3 balls are in bank 15; count them in [pinout](pinout.md) before
  committing, since the port would take most of what is left there.
- The magnetics are in the backplane jack, so the PHY pairs go to a11/c11 and a13/c13 directly, with the
  PHY's usual termination on the card.
- About 25 parts (PHY, crystal, bias and strap resistors, decoupling, coupling capacitors).

Not added yet: the FPGA's east side is one of the two areas where routing is blocked, and twelve 125 MHz
RGMII lines would have to leave through it. Decide after the open routing there is closed.

## transceiver lanes

The XC7A100T-FGG484 has four GTP lanes (0.5 to 6.6 Gb/s), all in use:

| lane | goes to |
|---|---|
| 0 | SFP0 |
| 1 | SFP1 |
| 2 | mezzanine DP0 |
| 3 | mezzanine DP1 |

Aurora / Chip2Chip / SpaceFibre links between FPGA cards normally run at 1.25 to 6.25 Gb/s, which is past
what this connector is specified for. Use the SFP cages (direct-attach copper cable or fibre) for those.
The BP_LINK lines cover the slower card-to-card link over the backplane itself.
