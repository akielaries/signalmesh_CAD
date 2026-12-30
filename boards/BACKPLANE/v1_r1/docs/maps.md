# backplane: heat, supply and crosstalk maps

Pictures of how the backplane behaves when it is powered: where it gets warm, how the supply current flows and
where signals run close enough to disturb each other. They come from `sim/physics/thermal/board_maps.py`, which
reads the real copper out of the board file, so re-running it after a layout change redraws everything.

Up: [backplane](README.md).

Interactive version: open [export/backplane_viewer.html](export/backplane_viewer.html) in a browser. It shows the
four copper layers stacked in 3D with the chosen map lit up on the copper; drag to turn, use the "spread layers"
slider to pull the layers apart, and move the pointer over a layer to read the value there.

## the words used here

| word | what it means |
|---|---|
| ambient | the air around the board; 25 C is assumed |
| temperature rise | how many degrees warmer than ambient a spot runs. +19 C at 25 C ambient is 44 C |
| dissipation | electrical power a part turns into heat, in watts (W) |
| still air / natural convection | no fan: warm air just rises off the board. The model uses one cooling number per face |
| copper layer | one sheet of copper tracks inside the board. This board has four: F.Cu (front), In1.Cu, In2.Cu, B.Cu (back) |
| plane | a layer that is mostly one solid sheet of copper (here ground). Planes spread heat and are the return path for signals |
| via | a plated hole that joins copper layers; it also carries heat between them |
| voltage drop (IR drop) | voltage lost in the copper itself: current (I) times the copper's resistance (R) |
| current density | how much current is squeezed through each millimetre of copper width, in A/mm. High values mean a narrow neck |
| Joule heating | heat made by current flowing through resistance, here the copper, the fuse and the shunts |
| shunt | a small known resistor in the supply path; measuring the voltage across it gives the current |
| crosstalk | one signal leaking into a neighbour that runs close beside it |
| coupling (0 to 1) | the crosstalk score used here: 1 / (1 + (gap / height)^2), where gap is the space to the nearest other signal and height is the distance down to the ground plane. Wide gaps or a close plane push it toward 0 |
| differential pair | two tracks that carry one signal as a difference (Ethernet, C2C). They are meant to couple, so a pair's own two tracks are not counted as crosstalk |
| EMI | electromagnetic interference: energy a board radiates or picks up. Not modelled here yet |

## how hot it gets

![temperature rise of the top copper](export/backplane_temperature.png)

Assumed heat: 2.7 W in total with all six slots loaded (4.9 A at 12 V in). The part powers are estimates from
datasheet efficiencies, not measurements.

| part | what it is | heat | board under it |
|---|---|---|---|
| U10 | IP178G Ethernet switch | 1.0 W | +19 C |
| F1 | 5 A fuse | 0.28 W at 4.9 A | +18 C |
| U1 | 5 V module | 0.35 W | +14 C |
| U9 | 3.3 V module for the switch | 0.20 W | +12 C |
| U2 | 3.3 V regulator | 0.17 W | +10 C |
| U11 | clock buffer | 0.10 W | +4 C |
| R10 to R15 | slot shunts | 4 to 23 mW each | follows the neighbourhood |

- Nothing here is hot: the worst spot is about 44 C in 25 C air. All the heat sits in the left third of the
  board (input, modules, switch); the slot area stays within a few degrees of ambient.
- The fuse area is nearly as warm as the switch although it makes a quarter of the heat, because the heat from the
  input track next to it adds up there (see the current map).
- These are board temperatures under each part. The part's own case runs warmer by its package resistance, which
  the model does not include.

The same heat on each layer, one colour scale. The inner ground plane carries the heat sideways, which is why all
four layers look alike:

![temperature on each layer](export/backplane_temperature_layers.png)

## how the supply current flows

![current density in the supply copper](export/backplane_current_density.png)

- Assumed loads: 1.5 A in slot 0 (compute card), 0.6 A in each other slot, 0.25 A and 0.12 A into the two modules.
- The hardest-working copper is the 2 mm track from the barrel jack up to the fuse: all 4.9 A, about 2.4 A/mm and
  5 A/mm where it necks at the fuse pad. The supply copper makes about 0.54 W of heat in total at these loads,
  and this track is its hottest stretch. Widening it, or adding a copper pour there, is the single change that
  would cool the input corner.
- The 4 mm rail along the top and the 2 mm slot feeds are relaxed (under 1 A/mm).

![voltage lost from the input](export/backplane_voltage_drop.png)

At these loads the supply loses up to about 190 mV on the way to the far slot: about 60 mV in the fuse, 6 to 15 mV
in a shunt, and roughly 120 mV in copper. On a 12 V bus that is 1.6 percent.

## where signals run close together

![crosstalk coupling map](export/backplane_crosstalk.png)

Strongest neighbours (score = millimetres run side by side, weighted by coupling):

| signals | layer | run together | gap | note |
|---|---|---|---|---|
| BP_LINK7 and BP_AUX_UART_TX | In2 | 134 mm | 0.25 mm | a fast link line beside the console UART |
| BP_TDM_D1 and BP_JTAG_TCK | In2 | 136 mm | 0.25 mm | audio data beside a clock: the pair to watch |
| S5_SPI_CS_N and S4_SPI_CS_N | B | 135 mm | 0.25 mm | slow chip selects, harmless |
| BP_LINK4 and BP_JTAG_TMS | In2 | 136 mm | 0.38 mm | |
| S5_PRESENT_N and S4_PRESENT_N | F | 120 mm | 0.25 mm | static lines, harmless |
| BP_SDA with BP_SCL and BP_ALERT_N | F, B | 110 to 170 mm | 0.25 to 0.38 mm | I2C, slow edges |

- The map only knows geometry: how close and how long. Whether it matters depends on how fast the edges are. A
  clock or data line with fast edges next to a quiet line is what to look at; two slow or static lines are not.
- On the long bus runs the tracks sit 0.25 mm apart over a ground plane 0.48 mm away, which gives a coupling of
  about 0.8 on this scale. Spacing those runs to 0.5 mm would bring it to about 0.5; 1 mm to about 0.2.
- Coupling between different layers is not counted. F and In2 are shielded from each other by the In1 ground
  plane; In2 and B face each other without a full plane between them.

## what the model is and is not

- A layered steady-state model: one temperature per copper layer and 0.5 mm cell, real copper shapes, vias and
  plated holes as heat bridges, one cooling coefficient per face (11 W/m2K, still air plus radiation).
- Expect about +/-25 percent on temperature rise. Use it to find hot spots and compare layout options.
- Not included: part packages, air flow around the cards plugged into the slots, heat conducted in from the
  cards, and anything that changes with time.
- Change the loads and part powers in `sim/physics/thermal/backplane.json` and re-run:
  `~/.venvs/mcb/bin/python sim/physics/thermal/board_maps.py sim/physics/thermal/backplane.json`
