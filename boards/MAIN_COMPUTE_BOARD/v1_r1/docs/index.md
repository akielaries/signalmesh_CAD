# MAIN_COMPUTE_BOARD v1_r1

General-purpose STM32H7 + Artix-7 compute card in the 3U Eurocard format (160 x 100 mm).
It is the brain for the signalmesh synth: the FPGA does the DSP and drives the on-board DAC,
and it can also drive RF or other front ends through the 40-pin FFC fast port.

- up: [signalmesh hardware](../../../../docs/index.md), [slot standard](../../../../docs/slot.md), [BACKPLANE](../../../BACKPLANE/v1_r1/docs/README.md)
- [connector pinouts](connectors.md): every connector, generated from the schematic
- [pin plans](pinout.md): STM32 balls, FPGA banks
- [backplane plan](backplane.md): what J21 carries, reserved pins, faster links
- [hardware reference](hardware.md): connectors, headers, buttons, LEDs, test points
- [power tree and sequencing](power.md)
- [PCB](pcb.md): stackup, impedance, net classes, floorplan
- [bus routing plan](bus_plan.md) and [DDR3 length targets](ddr_routing.md)
- [BGA escape status map](export/bga_escape_map.png)
- [performance and clocks](performance.md)
- [bring-up](bringup.md)
- [backplane system and Eurorack notes](system.md)
- FPGA pin constraints: `fpga/mcb_pins.xdc` (from `gen/xdcgen.py`)

## block diagram

![system block diagram](export/system.svg)

source: [system.drawio](system.drawio) (open in draw.io / diagrams.net to edit)

## key parts

| function | part | notes |
|---|---|---|
| MCU | STM32H755XIH6 (TFBGA265, 14 x 14 mm, 0.8 mm pitch) | LDO supply mode for VOS0 480 MHz. XIH3 is not a substitute (no VOS0) |
| FPGA | XC7A100T-2FGG484I | wire-bond plastic BGA, GTP max 6.25 Gb/s in this package |
| memory | MT41K256M16TW-107 | DDR3L x16, 800 Mb/s with internal VREF, MIG chip select disabled |
| boot/bitstream flash | MX66L2G45GXRI00 (24-ball BGA, 6x8 mm) | QUADSPI bank 1, 4-bit, 256 MB memory mapped. Top side, south of the STM32. One 2 Gb part replaced the two 1 Gb parts on 2026-12-29 |
| USB HS PHY | USB3300-EZK | ULPI, 24 MHz crystal |
| Ethernet switch | KSZ8863RLL | 3 ports: RJ45, backplane, RMII to the STM32; sources the 50 MHz REF_CLK |
| board ID / MAC | 24AA025E48 (U200) | I2C1 at 0x54: factory EUI-48 MAC address plus 128 bytes of user EEPROM |
| audio DAC | CS4344 + OPA1656 | ported from APM v7, -5 V from LM2662 |
| fast port | Hirose FH12-40S-0.5SH (J20) | 40-pin 0.5 mm FFC: 7 pairs + clock pair + 8 IO on FPGA bank 16, 3V3, 5V through a 0.5 A polyfuse |
| backplane | DIN 41612 C 3x32 male R/A | see [backplane](backplane.md) |

Sourcing: MX66L2G45GXRI00 is LCSC C2802777 (stock and price not checked). 2 Gb serial NOR only
comes as a 24-ball BGA or a 16-pin SOP (Macronix, Winbond W25Q02JV); there is no WSON-8 part at
this size. The 24-ball footprint is the common 5x5 map, so W25Q02JVTBIM or a 1 Gb 24-ball part
also fits.
