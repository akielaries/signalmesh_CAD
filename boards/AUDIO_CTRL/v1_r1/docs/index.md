# AUDIO_CTRL v1_r1

Passive front panel for the audio cards: slide pots, rotary pots and rotary switches. No processor and no
multiplexers. It is cabled to the audio cards and is not on the backplane.

Up: [signalmesh hardware](../../../../docs/index.md). Belongs to: [AUDIO_BOARD v2_r1](../../../AUDIO_BOARD/v2_r1/docs/index.md).

| item | value |
|---|---|
| board | 189.3 x 100 mm, 2 layers, 55 parts, 4 M2 holes |
| J1 | to the master card J119 "DRIVE CTRL", 10 way 0.5 mm FFC |
| J2 | to the FX card J125 "FILTER CTRL", 20 way |
| J3 | to the FX card J126 "FX CTRL", 20 way |

The pots make control voltages from each card's own 5 V; the switches drive the cards' enable and mode
inputs. The compute card reads positions through the audio cards' I2C ADCs and expanders, see
[control over the backplane I2C](../../../AUDIO_BOARD/v2_r1/docs/i2c_control.md).

Full notes (grounds, cable pinouts): `README.md` beside the project files.
