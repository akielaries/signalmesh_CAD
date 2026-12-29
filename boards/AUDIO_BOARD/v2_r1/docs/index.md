# AUDIO_BOARD v2_r1

Analog audio chain for the synth, downstream of the compute card: effects (drive, chorus), filter and master
output. The cards plug into the backplane and take their controls from the AUDIO_CTRL front panel.

Up: [signalmesh hardware](../../../../docs/index.md) / [slot standard](../../../../docs/slot.md).

- [control over the backplane I2C](i2c_control.md): expander and ADC addresses, register map for firmware
- design notes: `DESIGN.md` beside the project files
- front panel: [AUDIO_CTRL v1_r1](../../../AUDIO_CTRL/v1_r1/docs/index.md)

## at a glance

| item | value |
|---|---|
| board file | 160 x 201 mm, 4 layers, 705 parts |
| backplane connectors | J101, J102 (DIN 41612 type C) |
| card present | c29 of J101 and J102 tied to the card's ground (read by the backplane expander) |
| control cables | J119 DRIVE CTRL (10 way), J125 FILTER CTRL and J126 FX CTRL (20 way), 0.5 mm FFC |
| audio out | 1/4 inch left and right, 3.5 mm headphone |
| on the I2C bus | TCA9535 at 0x21 and 0x22, ADS7828 at 0x48, 0x49, 0x4A |
| rails made on the card | 3.3 V (AP2112K), 5 V (L78M05), negative rail by charge pump (LTC660) |

## what it uses from the slot

Bus voltage, +5V, ground, I2C, and the alert line (the expanders' interrupt outputs). Audio itself does not
run on the backplane: it comes from the compute card's DAC over coax.
