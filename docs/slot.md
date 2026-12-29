# slot standard

Every slot on the backplane and every card uses this pinout. The connector is DIN 41612 type C, 3 rows of
32 pins: the socket is on the backplane, the plug on the card. Source of truth: `docs/slot_pins.csv`; the
picture and the table below are generated from it by `tools/slotpins.py`.

Up: [signalmesh hardware](index.md). Implemented by: [BACKPLANE v1_r1](../boards/BACKPLANE/v1_r1/docs/README.md).

![slot connector pinout](export/slot_pinout.svg)

Open the picture on its own to hover a pin for its name.

## rules

- Row b, even positions 4 to 30, is ground. So every pin in rows a and c at an even position, and every
  signal pair at an odd position, has a ground pin beside it.
- A signal is one of three kinds:
  - **bus**: the same copper on every slot (CAN, I2C, RS-485, reset, alert, sync pulse, link lines, +5V).
  - **slot**: the same pins on every slot, but a separate line per slot (Ethernet port, sync clock, bus
    voltage through that slot's current monitor, slot address).
  - **chain**: from one slot to the next (none wired yet; proposed for JTAG and a daisy line).
- A card leaves every pin it does not use unconnected.
- Levels are 3.3 V unless the table says otherwise. Open-drain lines (reset, alert, I2C) are pulled up on the
  compute card.

## power on the slot

| pins | rail | limit |
|---|---|---|
| a1, b1, c1, a2, b2, c2 | bus voltage, 9 to 24 V as fed to the backplane (12 V when the compute card is fitted) | 5 A fuse for the whole system; each slot has its own 10 milliohm shunt and INA226 monitor |
| a30, c30 | +5V | 0.5 A shared by all slots |
| a3, b3, c3, a32, b32, c32, b4 to b30 even | ground | |

There is no negative rail and no 3.3 V rail on the slot today: a card makes what it needs.

## pin table

`code` is wired on the backplane today. *italic* is a proposal: reserved by name, not wired. Empty is free.

<!-- pins:begin -->
| pos | row a | row b | row c |
|---|---|---|---|
| 1 | `VBUS` | `VBUS` | `VBUS` |
| 2 | `VBUS` | `VBUS` | `VBUS` |
| 3 | `GND` | `GND` | `GND` |
| 4 | *TDM_BCLK* | `GND` | *TDM_FS* |
| 5 |  | *DAISY_IN* | `BP_CANH` |
| 6 | *TDM_D0* | `GND` | `BP_CANL` |
| 7 | `ETH_TXP` | *DAISY_OUT* | `ETH_TXN` |
| 8 | *TDM_D1* | `GND` | *TDM_D2* |
| 9 | `ETH_RXP` | *JTAG_TCK* | `ETH_RXN` |
| 10 | *BP_LINK3* | `GND` | *BP_LINK4* |
| 11 | `ETH2_TXP` | *JTAG_TMS* | `ETH2_TXN` |
| 12 | *BP_LINK5* | `GND` | *BP_LINK6* |
| 13 | `ETH2_RXP` | *JTAG_TDI* | `ETH2_RXN` |
| 14 | *HS0_P* | `GND` | *HS0_N* |
| 15 | `BP_RESET_N` | *JTAG_TDO* | `BP_ALERT_N` |
| 16 | *HS1_P* | `GND` | *HS1_N* |
| 17 | `BP_SYNC_CLK` |  | `BP_SYNC` |
| 18 | *TRIG0* | `GND` | *TRIG1* |
| 19 | `BP_LINK0` |  | `BP_LINK1` |
| 20 | *TRIG2* | `GND` | *TRIG3* |
| 21 | `BP_LINK2` |  | *BP_LINK7* |
| 22 | *AUX_UART_TX* | `GND` | *AUX_UART_RX* |
| 23 | `BP_RS485_A` |  | `BP_RS485_B` |
| 24 | *SPI_SCK* | `GND` | *SPI_MOSI* |
| 25 | `BP_SDA` |  | `BP_SCL` |
| 26 | *SPI_MISO* | `GND` | *SPI_CS_N* |
| 27 | `SLOT_ADDR0` |  | `SLOT_ADDR1` |
| 28 | *VNEG* | `GND` | *VNEG* |
| 29 | `SLOT_ADDR2` |  | *PRESENT_N* |
| 30 | `+5V` | `GND` | `+5V` |
| 31 | *+3V3_AUX* |  | *+3V3_AUX* |
| 32 | `GND` | `GND` | `GND` |
<!-- pins:end -->

## wired today

| group | pins | kind | notes |
|---|---|---|---|
| CAN | c5, c6 | bus | control bus, 120R at both ends of the backplane by solder jumper |
| Ethernet | a7/c7 (card transmits), a9/c9 (card receives) | slot | 10/100, one switch port per slot, no magnetics, 100 nF in series on the backplane |
| second Ethernet port | a11/c11, a13/c13 | slot | slot 0 only; free on slots 1 to 5 |
| reset, alert | a15, c15 | bus | open drain |
| sync | a17 clock, c17 pulse | slot / bus | 24.576 MHz from the backplane, one buffered line per slot |
| link lines | a19, c19, a21 | bus | general purpose, FPGA to FPGA |
| RS-485 | a23, c23 | bus | half duplex |
| I2C | a25, c25 | bus | also carries the slot power monitors, 0x40 to 0x45 |
| slot address | a27, c27, a29 | slot | the backplane grounds the 0 bits; slot 0 reads 000 |

## proposed additions

44 pins are free. The names below reserve 35 of them so that cards designed separately agree on where a
function goes. None of this is wired: adding a group means adding its nets to the backplane.

| group | pins | kind | why |
|---|---|---|---|
| TDM audio | a4, c4, a6, a8, c8 | bus | digital audio between cards without coax jumpers; the 24.576 MHz sync clock is already the master clock |
| more link lines | a10, c10, a12, c12, c21 | bus | LINK3 to LINK7, same use as LINK0 to 2 |
| fast pairs | a14/c14, a16/c16 | slot | two differential pairs from each slot to slot 0, for LVDS or similar |
| triggers | a18, c18, a20, c20 | bus | gate / trigger lines for modular use |
| console | a22, c22 | bus | a UART to reach a card without CAN or Ethernet |
| service SPI | a24, c24, a26, c26 | bus, chip select per slot | flash programming, simple peripherals |
| negative rail | a28, c28 | bus | only if a system wants one centrally; cards make their own today |
| card present | c29 | slot | a card grounds it so the compute card can see which slots are filled |
| 3.3 V standby | a31, c31 | bus | keeps a small controller alive with the bus voltage off |
| daisy, JTAG | b5, b7, b9, b11, b13, b15 | chain | odd row b pins have no ground neighbour: slow signals only |

Left free: b17 to b31 odd (9 pins).

A card can also describe itself: a small I2C EEPROM at 0x50 plus the slot address, holding the card type
and which optional groups it uses, lets the compute card check a system before it drives anything.
