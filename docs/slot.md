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
  - **chain**: from one slot to the next (JTAG data and the daisy line).
- A card leaves every pin it does not use unconnected.
- Levels are 3.3 V unless the table says otherwise. Open-drain lines (reset, alert, I2C) are pulled up on the
  compute card.

## power on the slot

| pins | rail | limit |
|---|---|---|
| a1, b1, c1, a2, b2, c2 | bus voltage, 9 to 24 V as fed to the backplane (12 V when the compute card is fitted) | 5 A fuse for the whole system; each slot has its own 10 milliohm shunt and INA226 monitor |
| a30, c30 | +5V | 0.5 A shared by all slots |
| a3, b3, c3, a32, b32, c32, b4 to b30 even | ground | |

The negative rail and 3.3 V aux pins are bussed between slots but have no source on the backplane: a card
makes what it needs, or one card feeds the rail for the others.

## pin table

`code` is wired on the backplane today. *italic* is a proposal: reserved by name, not wired. Empty is free.

<!-- pins:begin -->
| pos | row a | row b | row c |
|---|---|---|---|
| 1 | `VBUS` | `VBUS` | `VBUS` |
| 2 | `VBUS` | `VBUS` | `VBUS` |
| 3 | `GND` | `GND` | `GND` |
| 4 | `BP_TDM_BCLK` | `GND` | `BP_TDM_FS` |
| 5 |  | `BP_DAISY_IN` | `BP_CANH` |
| 6 |  | `GND` | `BP_CANL` |
| 7 | `ETH_TXP` | `BP_DAISY_OUT` | `ETH_TXN` |
| 8 | `BP_TDM_D0` | `GND` | `BP_TDM_D1` |
| 9 | `ETH_RXP` | `BP_JTAG_TCK` | `ETH_RXN` |
| 10 | `BP_LINK3` | `GND` | `BP_LINK4` |
| 11 | `ETH2_TXP` | `BP_JTAG_TMS` | `ETH2_TXN` |
| 12 | `BP_LINK5` | `GND` | `BP_LINK6` |
| 13 | `ETH2_RXP` | `BP_JTAG_TDI` | `ETH2_RXN` |
| 14 | *HS0_P* | `GND` | *HS0_N* |
| 15 | `BP_RESET_N` | `BP_JTAG_TDO` | `BP_ALERT_N` |
| 16 | *HS1_P* | `GND` | *HS1_N* |
| 17 | `BP_SYNC_CLK` |  | `BP_SYNC` |
| 18 | `BP_TRIG0` | `GND` | `BP_TRIG1` |
| 19 | `BP_LINK0` |  | `BP_LINK1` |
| 20 | `BP_TRIG2` | `GND` | `BP_TRIG3` |
| 21 | `BP_LINK2` |  | `BP_LINK7` |
| 22 | `BP_AUX_UART_TX` | `GND` | `BP_AUX_UART_RX` |
| 23 | `BP_RS485_A` |  | `BP_RS485_B` |
| 24 | `BP_SPI_SCK` | `GND` | `BP_SPI_MOSI` |
| 25 | `BP_SDA` |  | `BP_SCL` |
| 26 | `BP_SPI_MISO` | `GND` | `SPI_CS_N` |
| 27 | `SLOT_ADDR0` |  | `SLOT_ADDR1` |
| 28 | `BP_VNEG` | `GND` | `BP_VNEG` |
| 29 | `SLOT_ADDR2` |  | `PRESENT_N` |
| 30 | `+5V` | `GND` | `+5V` |
| 31 | `BP_3V3_AUX` |  | `BP_3V3_AUX` |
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
| link lines | a19, c19, a21, a10, c10, a12, c12, c21 | bus | LINK0 to LINK7, general purpose, FPGA to FPGA |
| RS-485 | a23, c23 | bus | half duplex |
| I2C | a25, c25 | bus | also carries the slot power monitors, 0x40 to 0x45 |
| slot address | a27, c27, a29 | slot | the backplane grounds the 0 bits; slot 0 reads 000 |
| TDM audio | a4 bit clock, c4 frame sync, a8 data out, c8 data in | bus | the 24.576 MHz sync clock is the master clock |
| triggers | a18, c18, a20, c20 | bus | gate / trigger lines |
| console UART | a22 (compute to cards), c22 (cards to compute) | bus | cards must release c22 when not addressed |
| service SPI | a24 clock, c24 MOSI, a26 MISO | bus | chip select is per slot, next line |
| SPI chip select | c26 | slot | active low, one line per slot, driven by the backplane expander: I2C 0x26, port 0, bit n = slot n. Idles high |
| card present | c29 | slot | a card ties it to ground. Read on the same expander, port 1, bit n = slot n. 0 = card fitted |
| JTAG | b9 TCK, b11 TMS, b13 TDI, b15 TDO | bus, chain | TDO of slot n feeds TDI of slot n + 1; slot 5 returns to slot 0 |
| daisy line | b5 in, b7 out | chain | out of slot n into slot n + 1; open at both ends |
| negative rail | a28, c28 | bus | copper only: nothing on the backplane feeds it |
| 3.3 V aux | a31, c31 | bus | copper only: nothing on the backplane feeds it |

The groups from TDM audio down were added on 2026-12-28. They are passive copper on inner layer 2: no
termination, pull-ups or drivers on the backplane. No card uses them yet.

- A chain is broken by an empty slot. A card that does not use JTAG or the daisy line should link its
  in pin to its out pin.
- The negative rail and the 3.3 V aux rail run on 0.5 mm inner tracks: keep them under about 1 A.
- Odd row b pins (JTAG, daisy) have no ground pin beside them: slow signals only.
- Chip select and card present come from a TCA9555 on the backplane (U12, left of slot 0, added
  2026-12-29). Its pins have 100k pull-ups and start as inputs, so every chip select is high and an empty
  slot reads 1 until the compute card writes to it. A chip select changes at I2C speed: set it, run the
  SPI transfer, release it. Address 0x26 leaves 0x20 to 0x25 and 0x27 for expanders on cards.
- Every card must tie c29 to its ground. MAIN_COMPUTE_BOARD (J21) and both AUDIO_BOARD cards (J101, J102)
  do since 2026-12-29.

## still proposed, not wired

| group | pins | open question |
|---|---|---|
| fast pairs | a14/c14, a16/c16 | where they go. A pair from every slot to slot 0 does not fit: slot 0 would need ten pairs on the same four pins. A shared multi-drop pair does not lay out flat on in-line pins either. Needs a decision before wiring |

Free: a5, a6 and the odd row b pins from b17 to b31 (10 pins).

A card can also describe itself: a small I2C EEPROM at 0x50 plus the slot address, holding the card type
and which optional groups it uses, lets the compute card check a system before it drives anything.
