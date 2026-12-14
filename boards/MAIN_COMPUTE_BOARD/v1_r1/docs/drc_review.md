# rule check review (2026-12-13)

From `kicad-cli pcb drc` on the board after the straightening and stub cleanup. 107 connections open.

```
courtyard overlaps and holes in outlines:
  courtyards_overlap: U25 @175.0,135.5 / C270 @179.2,133.2
  courtyards_overlap: C232 @99.4,130.7 / C233 @101.3,130.7
  courtyards_overlap: U24 @175.0,126.0 / C258 @179.4,127.6
  courtyards_overlap: L2 @93.8,137.0 / C12 @90.2,137.8
  courtyards_overlap: H5 @118.5,71.5 / J20 @150.0,69.5
  courtyards_overlap: R136 @178.6,142.4 / J24 @181.2,143.3
  courtyards_overlap: C4 @93.0,117.1 / L1 @96.5,118.5
  courtyards_overlap: C4 @93.0,117.1 / U2 @89.0,118.5
  courtyards_overlap: H3 @67.5,57.0 / J1 @62.2,57.8
  courtyards_overlap: J20 @150.0,69.5 / H6 @181.5,71.5
  pth_inside_courtyard: PTH pad 1 [GND] of H6 @179.5,71.5 / J20 @150.0,69.5
  courtyards_overlap: J22 @168.8,143.3 / C256 @171.0,140.4
  courtyards_overlap: C266 @179.0,140.4 / J24 @181.2,143.3
  courtyards_overlap: J23 @163.4,126.0 / TP30 @163.4,129.2
clearance violations by rule and board area (20 mm squares):
  netclass 'PWR' 0.1500: 183 [('x80-100 y120-140', 30), ('x120-140 y100-120', 20), ('x60-80 y100-120', 19), ('x80-100 y100-120', 17), ('x100-120 y40-60', 14)]
  netclass 'DDR' 0.1500: 106 [('x100-120 y120-140', 105), ('x80-100 y120-140', 1)]
  netclass 'DIFF100' 0.1500: 105 [('x120-140 y60-80', 57), ('x100-120 y60-80', 33), ('x60-80 y100-120', 15)]
  netclass 'USB90' 0.1500: 55 [('x140-160 y100-120', 13), ('x60-80 y140-160', 13), ('x80-100 y120-140', 8), ('x120-140 y100-120', 8), ('x100-120 y120-140', 6)]
  rule 'DAC clearance' 0.3000: 32 [('x120-140 y100-120', 13), ('x140-160 y120-140', 8), ('x160-180 y120-140', 4), ('x140-160 y100-120', 3), ('x140-160 y80-100', 3)]
  rule 'BGA escape' 0.0900: 16 [('x120-140 y60-80', 16)]
  netclass 'SE50' 0.1270: 2 [('x120-140 y100-120', 2)]
pair-gap violations by pair: [('MEZZ_GBTCLK0_M2C', 21), ('GTP3_TX', 21), ('MEZZ_DP1_M2C', 20), ('GTP1_RX', 14), ('MEZZ_DP0_M2C', 12), ('GTP_REFCLK1', 10), ('MEZZ_LA19', 10), ('GTP2_TX', 9), ('MEZZ_LA30', 9), ('GTP0_RX', 8), ('MEZZ_LA20', 8), ('GTP_REFCLK0', 7), ('MEZZ_LA02', 6), ('MEZZ_LA21', 6), ('MEZZ_LA23', 6), ('REFCLK0_OSC', 5), ('MEZZ_LA04', 5), ('MEZZ_LA06', 5), ('MEZZ_DP0_C2M', 4), ('SFP1_RD', 3), ('GTP1_TX', 3), ('MEZZ_LA18_CC', 3), ('GTP0_TX', 2), ('SFP1_TD', 1), ('MEZZ_LA05', 1)]
```
