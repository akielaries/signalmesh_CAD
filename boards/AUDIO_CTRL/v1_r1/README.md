# AUDIO_CTRL v1_r1

Passive front panel for the two audio cards (AUDIO_BOARD v2_r1), an OSC_CTRL cousin: slide pots, rotary
pots and rotary switches only, no processor, no muxes. The pots make the control voltages directly from
each card's own +5 V (and -5 V on the master cable); the switches drive the cards' enable and mode inputs.

The STM32 does not talk to this board. It reads the pot positions and switch states through the audio
cards' I2C ADC and I2C expander (the switch pins become 5 V tolerant expander inputs on the cards), and
drives the actual effect enables in firmware.

Board: 189.3 x 100 mm, 2 layers (JLCPCB economic: 0.25 mm signals, 0.4 mm supply and ground, 0.6 / 0.3 mm
vias), ground pour on both sides, 4 M2 holes in the corners. The rear edge (top in the pictures) carries
the three cable connectors; the rotary pots and switches sit on the front edge with their shafts past it,
as on OSC_CTRL. Pictures: `gen/out/AUDIO_CTRL_3d_top.png`, `gen/out/AUDIO_CTRL_3d_bottom.png`.

## grounds

The master card's ground (GND) and the fx card's ground (FX_GND) are kept apart here, as on the cards,
which join them only at the backplane. The pour is split under the MASTER / DRIVE group (GND) and the
FILTER and FX groups (FX_GND). The mounting holes have no net, so a metal front panel does not join them.

## connectors and cable

| panel | mates | card connector | part on the panel |
|---|---|---|---|
| J1 | MASTER J119 "DRIVE CTRL" | Hirose FH12-10S-0.5SH | GCT FFC2B28-10-G (land pattern derived from the -20, verify) |
| J2 | FX J125 "FILTER CTRL" | Hirose FH12-20S-0.5SH | GCT FFC2B28-20-G |
| J3 | FX J126 "FX CTRL" | Hirose FH12-20S-0.5SH | GCT FFC2B28-20-G |

Pin n on the panel is pin n on the card. Cable: 0.5 mm pitch FFC, 10 and 20 way. The card's FH12 is a
bottom contact part (cable contacts face the card); the GCT FFC2B28 has contacts top and bottom, so the
panel end takes the cable either way up. A standard type A (same side) cable works; a type B works too.
The only rule is to insert the panel end so the conductor on card pin 1 lands on the panel's pin 1 (the
silk dot; pin 1 is the right hand end of each connector seen from the front). Check with a meter on TP1 /
TP4 / TP6 (+5 V) before turning any knob.

J1 (10 pin, master card rails):

| pin | net | use |
|---|---|---|
| 1 | +5V | fused (F1) to DRV_+5V |
| 2 | -5V | fused (F2) to DRV_-5V |
| 3, 5, 7 | GND | master ground |
| 4 | FXA_CV1 | DRIVE slide |
| 6 | FXA_D1 | DRIVE D1 switch |
| 8 | TREM_RATE_FFC | RATE rotary |
| 9 | TREM_DEPTH_FFC | DEPTH slide |
| 10 | TREM_EN_FFC | TREM ON switch |

J2 (20 pin, fx card): 1 FX_+5V (fused, F3, to FILT_+5V), 2 and 11 FX_GND, 3 MF_CV_CUTOFF, 4 VCF_CV_CUTOFF,
5 MF_CV_RES, 6 CV_VCA, 7 CV_MOD, 8 MODE_A, 9 MODE_B, 10 VCF_MODE_SEL, 12-20 not connected.

J3 (20 pin, fx card): 1 FX_+5V (fused, F4, to FX_+5V), 2 and 6 FX_GND, 3 FXB_CV1, 4 FXB_D1, 5 FXB_EN3,
7 DLY_TIME_FFC, 8 DLY_FB_FFC, 9 DLY_MIX_FFC, 11 REV_MIX_FFC, 12 REV_EN_FFC, 14 DLY_EN_FFC, 10, 13, 15-20
not connected.

Each cable's supply gets a 0.2 A hold polyfuse, a 100 nF cap at the connector, test points (TP1-TP7) and
a green power LED with 4.7k (D1 master, D2 filter, D3 fx). J2 and J3 each feed their own panel rail, so
the two fx cables are not paralleled through the panel.

## controls

All pots 10k (the OSC_CTRL parts: Bourns PTA4543 slides, Piher PC-16 rotaries), switches Alps SRBM149501
(1 pole, 4 positions). Slide up / rotary clockwise raises the voltage: pin 3 (top / clockwise end) is the
high end. Loads below are what the card puts on the pin.

| group | label | ref | card pin | range | card input / load | wiring |
|---|---|---|---|---|---|---|
| MASTER / DRIVE | DRIVE | RV1 slide | J119-4 FXA_CV1 | -4.0 .. +5 V | 100k into each of two LM13700 bias pins, which sit about 1.2 V above -5 V (-3.8 V): 50k to -3.8 V | bipolar: top to DRV_+5V, bottom to DRV_-5V through R2 1.1k, so the bottom of the travel sits just below -3.8 V and turns the drive vca fully off (0 .. 88 uA); a 0 .. 5 V pot could only span 38 .. 88 uA |
| | DRIVE D1 | S1 | J119-6 FXA_D1 | 0 / 5 V | 4053 select, no pull on the card | positions 1-2 GND, 3-4 DRV_+5V |
| | RATE | RV2 rotary | J119-8 TREM_RATE_FFC | 0 .. 5 V | 1k + 100k to a virtual ground (101k), about 0.5 .. 12 Hz | GND to DRV_+5V |
| | DEPTH | RV3 slide | J119-9 TREM_DEPTH_FFC | 0 .. 5 V | 101k to a virtual ground | GND to DRV_+5V |
| | TREM ON | S2 | J119-10 TREM_EN_FFC | 0 / 5 V | 100k pull-down on the card (open = off) | positions 1-2 GND, 3-4 DRV_+5V |
| FILTER | CUTOFF | RV4 rotary | J125-3 MF_CV_CUTOFF | 0 .. 5 V | four 100k into LM13700 bias pins at -3.8 V: 25k to -3.8 V. the pot output sags in mid travel (2.5 V reads about 1.9 V); monotonic | GND to FILT_+5V |
| | CUTOFF 2 | RV5 rotary | J125-4 VCF_CV_CUTOFF | 0 .. 5 V | 100k into an op-amp virtual ground (summed with MOD) | GND to FILT_+5V |
| | RES | RV6 slide | J125-5 MF_CV_RES | 0 .. 5 V | two 100k into bias pins at -3.8 V (50k) | GND to FILT_+5V |
| | VCA | RV7 slide | J125-6 CV_VCA | 0 .. 5 V | two 100k into bias pins at -3.8 V (50k) | GND to FILT_+5V |
| | MOD | RV8 slide | J125-7 CV_MOD | 0 .. 5 V | 100k into the same virtual ground as CUTOFF 2 | GND to FILT_+5V |
| | MODE | S3 | J125-8 MODE_A, J125-9 MODE_B | 2 bit | 4052 select (A = bit 0), no pull on the card | common to FILT_+5V; position 1 open = LP (00), 2 to MODE_A = BP (01), 3 to MODE_B = HP (10), 4 through D4 / D5 (1N4148WS) to both = NOTCH (11); R4 / R5 100k pull-downs on the panel. high is 5 V or about 4.3 V through a diode |
| | MODE SEL | S4 | J125-10 VCF_MODE_SEL | 0 / 5 V | 4053 select, no pull on the card | positions 1-2 FX_GND, 3-4 FILT_+5V |
| FX | CHORUS | RV9 slide | J126-3 FXB_CV1 | 0 .. 5 V | 220k into the MN3101 clock node (47k there) | FX_GND to FX_+5V |
| | CHORUS D1 | S5 | J126-4 FXB_D1 | 0 / 5 V | chorus enable, left (4053), 100k pull-down | positions 1-2 FX_GND, 3-4 FX_+5V |
| | CHORUS ON | S6 | J126-5 FXB_EN3 | 0 / 5 V | chorus enable, right (4053), 100k pull-down | positions 1-2 FX_GND, 3-4 FX_+5V |
| | TIME | RV10 rotary | J126-7 DLY_TIME_FFC | 0 .. 4.76 V | 1k + 100k; the PT2399 delay runs about 45 ms at 0 V to 480 ms near 4.8 V, rising steeply above 4 V, and stalls above 4.8 V | FX_GND to the pot, top through R7 510R to FX_+5V (caps the top at 4.76 V). part value "10k C taper" (reverse log), so the long delays get most of the travel |
| | FEEDBACK | RV11 slide | J126-8 DLY_FB_FFC | 0 .. 5 V | 101k to a virtual ground | FX_GND to FX_+5V |
| | DLY MIX | RV12 slide | J126-9 DLY_MIX_FFC | 0 .. 5 V | 101k to a virtual ground | FX_GND to FX_+5V |
| | DELAY ON | S7 | J126-14 DLY_EN_FFC | 0 / 5 V | 100k pull-down | positions 1-2 FX_GND, 3-4 FX_+5V |
| | REV MIX | RV13 slide | J126-11 REV_MIX_FFC | 0 .. 5 V | 101k to a virtual ground | FX_GND to FX_+5V |
| | REVERB ON | S8 | J126-12 REV_EN_FFC | 0 / 5 V | 100k pull-down | positions 1-2 FX_GND, 3-4 FX_+5V |

Every on / off switch drives its pin both ways (to ground or to +5 V), so the level does not depend on a
pull resistor the card may or may not have; where the card has a 100k pull-down, an unplugged cable still
reads off. A 10k pot is at most 2.5k source impedance, small against the 100k card inputs, and the newer inputs
(tremolo, delay, reverb) have 1k + 100 nF on the card that filters wiper noise. No series resistor is
needed on any CV.

Only DRIVE goes negative. The fx cables carry no -5 V, so every fx control is 0 .. 5 V.

## files

| file | what |
|---|---|
| AUDIO_CTRL.kicad_pro / .kicad_sch / MASTER, FILTER, FX .kicad_sch | project and schematic (one sheet per cable) |
| AUDIO_CTRL.kicad_pcb | routed board |
| AUDIO_CTRL.pretty, AUDIO_CTRL.kicad_sym, 3dmodels/, fp-lib-table, sym-lib-table | project libraries: the OSC_CTRL parts copied from my_footprints, plus the 10 pin GCT connector |
| gen/run.sh | rebuilds everything below in order |
| gen/lib.py | project libraries |
| gen/pro.py | project settings from OSC_CTRL's, with JLCPCB 2 layer rules and the PWR net class |
| gen/build.py | schematic (uses MAIN_COMPUTE_BOARD/v1_r1/gen/sch.py) and its ERC / netlist |
| gen/pcb.py | placement, outline, holes, pours, silkscreen, connector fan-outs |
| gen/finish.py | after routing: trims unused fan-out tails, squares off-grid pad entries, checks 0 / 45 / 90 |
| gen/title_art.txt | back silkscreen title block art (MAIN_COMPUTE_BOARD/v1_r1/gen/titleblock.py) |
| gen/out/ | netlist, ERC / DRC reports, router log, the placed (unrouted) board, renders |

Routing: KiCad Routing Tools plugin (`route.py`, `KICAD_IMPROVEMENT_GATE=0`, F.Cu and B.Cu, 0.25 mm
signals, 0.4 mm supply and ground, `--escalation off --strict-sizes --keep-input-copper`), all 36 nets
routed. The plugin cannot leave 0.5 mm pitch pads, so `gen/pcb.py` lays a 45 degree fan from each
connector to a 1.25 mm pitch first; supply pins run 0.25 mm inside that fan. The router also added a few
0.8 / 2 mm ground straps between pour islands.

## checks (2026-12-21)

- ERC: 0 errors, 0 warnings.
- DRC with schematic parity and zone refill: 0 unconnected, 0 parity issues, 8 silkscreen warnings: the
  outlines of the four rotary pots (RV2, RV4, RV5, RV10) cross the front edge, because their bodies and
  shafts overhang it by design (same as OSC_CTRL).
- All tracks at 0 / 45 / 90 degrees.

## verify before ordering

- GCT FFC2B28-10-G land pattern: derived from the -20 (same pitch, pads and tabs, body 5 mm shorter); no
  3D model for it.
- SRBM149501 position order: the schematic takes pads 2F-5F as positions 1-4 in rotation order. If the Alps
  drawing differs, the on / off groups and the MODE order (LP, BP, HP, NOTCH) move with it.
- PC-16 10k C taper (reverse log) for TIME: if it is not available, a linear part works with the long
  delays crowded into the last 15 % of the travel.
- If the card ADC samples FXA_CV1 directly, it sees down to -4 V: it needs an offset / divider or a clamp on
  the card side.
- Card ends of the cables: the FX card's control pins are moving to the I2C expander in a parallel job;
  re-check J119 / J125 / J126 pinouts against the card before ordering.
