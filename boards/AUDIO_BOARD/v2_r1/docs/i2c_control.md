# audio cards: control over the backplane I2C

Firmware register map for the STM32 on the compute card (I2C1, 3.3 V, pull-ups on the compute card). Both audio
cards sit on the same bus as the compute card's TCA9535 (0x20) and the backplane INA226 monitors (0x40-0x45).
The expanders' INT pins are open drain onto BP_ALERT_N (DIN c15, STM32 PG10, active low, shared by every card).

| card | part | ref | 7-bit address | straps |
|---|---|---|---|---|
| MASTER | TCA9535 16-bit I/O expander | U1100 | 0x21 | A0 = +3V3, A1 = A2 = GND |
| MASTER | ADS7828 8-ch 12-bit ADC | U1103 | 0x48 | A0 = A1 = GND |
| FX | TCA9535 16-bit I/O expander | U1202 | 0x22 | A1 = FX_+3V3, A0 = A2 = FX_GND |
| FX | ADS7828 (filter pots, J125) | U1204 | 0x49 | A0 = VDD, A1 = GND |
| FX | ADS7828 (fx pots, J126) | U1205 | 0x4A | A1 = VDD, A0 = GND |

Datasheets used: TI SCPS201F (TCA9535, rev. September 2026) and TI SBAS181C (ADS7828, rev. March 2005).

## TCA9535 registers

| reg | name | notes |
|---|---|---|
| 0x00 / 0x01 | input port 0 / 1 | reading clears INT |
| 0x02 / 0x03 | output port 0 / 1 | power-up 0xFF, but the pins are inputs until configured |
| 0x04 / 0x05 | polarity inversion | leave 0x00 |
| 0x06 / 0x07 | configuration, 1 = input | power-up 0xFF (all inputs) |

At power-up every pin is an input, so the outputs float and the 100k pull-downs on the cards set the state
(see defaults). Init order: write the output registers first, then the configuration registers, so no output
glitches high. Unused pins are not connected: configure them as outputs driven low. The TCA9535 has no internal
pull-ups. INT asserts when an input pin changes and clears when its input register is read.

All outputs are 3.3 V push-pull. MUTE and MONO drive npn stages on the master directly; every other output goes
through a 74AHCT buffer on the card's +5 V (TTL thresholds) because the 4053 / 4052 selects on +/-5 V need
more than 3.3 V. Inputs are 5 V tolerant; every panel switch drives its pin to the card's +5 V or ground
(4.3 V through a diode for the filter MODE knob), so the inputs see 0 to 5.2 V and never go negative.

### MASTER expander, 0x21

| pin | dir | net | function | 1 means | default (pull-down) |
|---|---|---|---|---|---|
| P00 | out | MUTE_IO | forces the output mute relays off (R980 / R981 -> MUTE) | muted | 0: not forced; the 2 s power-up mute still runs |
| P01 | out | MONO_IO | mono switch (R900 / R901 -> MONO) | mono | 0: stereo |
| P02 | out | TREM_EN_IO | tremolo in, via U1101 -> TREM_EN_DRV -> R803 -> TREM_EN | tremolo in | 0: bypass |
| P03 | out | FXA_D1_IO | drive output mux U41, via U1102 -> FXA_D1 | output through the level vca (DRV_VCA_x) | 0: plain drive output (DRV_x) |
| P04-P07 | - | - | not connected | | |
| P10 | in | TREM_EN_SW | panel TREM ON switch, J119 pin 10, 100k pull-down R802 | on | 0 with the cable unplugged |
| P11 | in | FXA_D1_SW | panel DRIVE D1 switch, J119 pin 6, 100k pull-down R1102 | on | 0 |
| P12-P17 | - | - | not connected | | |

Suggested config: reg 0x06 = 0x00, reg 0x07 = 0x03 (P10, P11 inputs).

### FX expander, 0x22

| pin | dir | net | drives / reads | 1 means | default |
|---|---|---|---|---|---|
| P00 | out | DLY_EN_IO | U1203 -> DLY_EN_DRV -> R304 -> DLY_EN (delay 4053) | delay in | 0: bypass |
| P01 | out | REV_EN_IO | U1203 -> REV_EN_DRV -> R402 -> REV_EN (reverb 4053) | reverb in | 0: bypass |
| P02 | out | FXB_EN3_IO | U1203 -> FXB_EN3 (chorus 4053 U76, right) | chorus in, right | 0: dry |
| P03 | out | MODE_A_IO | U1203 -> MODE_A (filter 4052s U33 / U37, bit 0) | | 0 |
| P04 | out | MODE_B_IO | U1203 -> MODE_B (bit 1) | | 0: MODE 00 = low pass |
| P05 | out | VCF_MODE_SEL_IO | U1203 -> VCF_MODE_SEL (4053 U6) | input through the LM13700 vcf / vca | 0: vcf / vca bypassed |
| P06 | out | FXB_D1_IO | U1203 -> FXB_D1 (chorus 4053 U76, left) | chorus in, left | 0: dry |
| P07 | - | - | not connected | | |
| P10 | in | DLY_EN_SW | DELAY ON, J126 pin 14, pull-down R303 | on | 0 |
| P11 | in | REV_EN_SW | REVERB ON, J126 pin 12, pull-down R401 | on | 0 |
| P12 | in | FXB_EN3_SW | CHORUS ON, J126 pin 5, pull-down R1207 | on | 0 |
| P13 | in | MODE_A_SW | MODE knob bit 0, J125 pin 8, pull-down R1208 | | 0 |
| P14 | in | MODE_B_SW | MODE knob bit 1, J125 pin 9, pull-down R1209 | | 0 |
| P15 | in | VCF_MODE_SEL_SW | MODE SEL switch, J125 pin 10, pull-down R1210 | | 0 |
| P16 | in | FXB_D1_SW | CHORUS D1 switch, J126 pin 4, pull-down R1211 | | 0 |
| P17 | - | - | not connected | | |

Filter mode (MODE_B, MODE_A): 00 low pass, 01 band pass, 10 high pass, 11 notch (4052 X0..X3).
Suggested config: reg 0x06 = 0x00, reg 0x07 = 0x7F (P10-P16 inputs).

The switches no longer drive the circuits: to follow the panel, firmware copies input port 1 bit n to output
port 0 bit n (P1n -> P0n on the FX card; P10 -> P02 and P11 -> P03 on the master), or overrides it.

## ADS7828

Command byte (write after the address): `1 C2 C1 C0 1 1 0 0` = single ended, internal 2.5 V reference on, adc on.
Keep PD1 PD0 = 11 so the reference stays up (it needs time to settle after the first enable; 100 nF on REF).
Then read two bytes: `0000 D11..D8`, `D7..D0`, straight binary, 0.6104 mV per code.

| channel | command |
|---|---|
| CH0 | 0x8C |
| CH1 | 0xCC |
| CH2 | 0x9C |
| CH3 | 0xDC |
| CH4 | 0xAC |
| CH5 | 0xEC |
| CH6 | 0xBC |
| CH7 | 0xFC |

### channel map and scaling

Every tap is 100k from the panel line to the adc pin, a divider and 100 nF at the pin, so the pots see at
least 128k and the readings settle in a few ms (read no faster than every 20 ms per channel for full accuracy).

Unipolar taps (100k / 82k): Vadc = 0.4506 x V, so **V = code x 1.3547 mV** (full scale 5.549 V; 5.0 V reads
3691).

Bipolar tap on FXA_CV1 (100k from the line, 56k to +3V3, 56k to GND, BAT54S clamp to GND and +3V3):
Vadc = 0.21875 x V + 1.2891 V, so **V = code x 2.7902 mV - 5.893 V** (full scale -5.89 .. +5.53 V; -4.0 V reads
678, 0 V reads 2112, +5.0 V reads 3904). The 1.289 V offset follows +3V3 (AP2112, +/-1.5 %), so calibrate the
zero once if it matters, for example with the DRIVE slide at its bottom end (about -4.0 V on the AUDIO_CTRL
panel). The clamp only conducts outside -0.3 .. 3.6 V at the pin, which the divider keeps the line from reaching
for anything between -7 V and +10 V.

| card | adc | ch | net | panel control (J pin) | range | scaling |
|---|---|---|---|---|---|---|
| MASTER | 0x48 | CH0 | FXA_CV1 | DRIVE slide (J119-4) | -4.0 .. +5 V | bipolar |
| MASTER | 0x48 | CH1 | TREM_RATE_FFC | RATE (J119-8) | 0 .. 5 V | unipolar |
| MASTER | 0x48 | CH2 | TREM_DEPTH_FFC | DEPTH (J119-9) | 0 .. 5 V | unipolar |
| FX | 0x49 | CH0 | MF_CV_CUTOFF | CUTOFF (J125-3) | 0 .. 5 V (sags mid travel under the card's 25k load) | unipolar |
| FX | 0x49 | CH1 | VCF_CV_CUTOFF | CUTOFF 2 (J125-4) | 0 .. 5 V | unipolar |
| FX | 0x49 | CH2 | MF_CV_RES | RES (J125-5) | 0 .. 5 V | unipolar |
| FX | 0x49 | CH3 | CV_VCA | VCA (J125-6) | 0 .. 5 V | unipolar |
| FX | 0x49 | CH4 | CV_MOD | MOD (J125-7) | 0 .. 5 V | unipolar |
| FX | 0x4A | CH0 | FXB_CV1 | CHORUS (J126-3) | 0 .. 5 V | unipolar |
| FX | 0x4A | CH1 | DLY_TIME_FFC | TIME (J126-7) | 0 .. 4.76 V | unipolar |
| FX | 0x4A | CH2 | DLY_FB_FFC | FEEDBACK (J126-8) | 0 .. 5 V | unipolar |
| FX | 0x4A | CH3 | DLY_MIX_FFC | DLY MIX (J126-9) | 0 .. 5 V | unipolar |
| FX | 0x4A | CH4 | REV_MIX_FFC | REV MIX (J126-11) | 0 .. 5 V | unipolar |

Unused channels (master CH3-CH7, FX CH5-CH7) are open: do not read them.
Accuracy: the ADS7828 input leakage is up to +/-1 uA, which through the taps' source resistance (45k unipolar,
22k bipolar) is up to about +/-0.1 V at the panel in the worst case (typically far less); the panel reading is
for display and soft takeover, not for setting the circuits.
