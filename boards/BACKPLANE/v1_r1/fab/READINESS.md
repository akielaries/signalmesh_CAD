# fab readiness: BACKPLANE

| check | state |
|---|---|
| DRC errors (excluding unconnected) | 0 |
| unconnected (DRC report, capped at 499) | 0 |
| dangling vias / track ends (leftovers to clean before fab) | 0 |
| BOM lines / parts | 47 / 149 |
| parts without an LCSC number | 147 in 45 lines |
| placed parts top / bottom | 152 / 0 |
| copper layers in gerbers | 4 (F.Cu, In1.Cu, In2.Cu, B.Cu) |

Rotations in the CPL are KiCad's; JLCPCB applies per-part corrections for some packages, so check their preview before ordering. Both sides are populated, so assembly is double-sided.

## BOM lines without an LCSC number

| value | footprint | qty | refs |
|---|---|---|---|
| 100nF | C_0402_1005Metric | 44 | C22-C61,C68,C70-C72 |
| GREEN | LED_0603_1608Metric | 12 | D1-D12 |
| 10uF | C_1206_3216Metric | 10 | C3,C4,C8,C10,C12,C14,C16,C18,C20,C21 |
| 1k | R_0603_1608Metric | 10 | R3,R19-R27 |
| 100nF | C_0603_1608Metric | 9 | C2,C7,C9,C11,C13,C15,C17,C19,C74 |
| 33 | R_0402_1005Metric | 7 | R28,R30-R35 |
| 10m 1% | R_2512_6332Metric | 6 | R10-R15 |
| 120 | R_0603_1608Metric | 4 | R4-R7 |
| 33pF | C_0402_1005Metric | 3 | C65-C67 |
| 600R@100MHz | L_0603_1608Metric | 3 | FB2-FB4 |
| 1uF | C_0603_1608Metric | 2 | C5,C6 |
| 10uF | C_0805_2012Metric | 2 | C62,C63 |
| 1uF | C_0402_1005Metric | 2 | C64,C73 |
| 390 | R_0603_1608Metric | 2 | R8,R9 |
| 470uF 35V | CP_Radial_D10.0mm_P5.00mm | 1 | C1 |
| 10nF | C_0402_1005Metric | 1 | C69 |
| 5A | Fuse_1812_4532Metric | 1 | F1 |
| 12V IN 5.5x2.1 | BarrelJack_Horizontal | 1 | J1 |
| VIN + | Banana_Jack_1Pin | 1 | J2 |
| GND | Banana_Jack_1Pin | 1 | J3 |
| SLOT0 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J4 |
| SLOT1 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J5 |
| SLOT2 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J6 |
| SLOT3 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J7 |
| SLOT4 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J8 |
| SLOT5 | DIN41612_C_3x32_Female_Vertical_THT | 1 | J9 |
| HR911105A | RJ45_Hanrun_HR911105A_Horizontal | 1 | J10 |
| 4.7k | R_0603_1608Metric | 1 | R1 |
| 1.5k | R_0603_1608Metric | 1 | R2 |
| 6.19k 1% | R_0402_1005Metric | 1 | R16 |
| 47k | R_0402_1005Metric | 1 | R17 |
| 4.7k | R_0402_1005Metric | 1 | R18 |
| 10k | R_0402_1005Metric | 1 | R29 |
| R-78E5.0-0.5 | Converter_DCDC_RECOM_R-78E-0.5_THT | 1 | U1 |
| AP2112K-3.3 | SOT-23-5 | 1 | U2 |
| INA226 0x40 | MSOP-10_3x3mm_P0.5mm | 1 | U3 |
| INA226 0x41 | MSOP-10_3x3mm_P0.5mm | 1 | U4 |
| INA226 0x42 | MSOP-10_3x3mm_P0.5mm | 1 | U5 |
| INA226 0x43 | MSOP-10_3x3mm_P0.5mm | 1 | U6 |
| INA226 0x44 | MSOP-10_3x3mm_P0.5mm | 1 | U7 |
| INA226 0x45 | MSOP-10_3x3mm_P0.5mm | 1 | U8 |
| R-78E3.3-0.5 | Converter_DCDC_RECOM_R-78E-0.5_THT | 1 | U9 |
| IP178G | VQFN-68-1EP_8x8mm_P0.4mm_EP4.3x4.3mm | 1 | U10 |
| TCA9555 0x26 | TSSOP-24_4.4x7.8mm_P0.65mm | 1 | U12 |
| 25MHz 20pF | Crystal_SMD_3225-4Pin_3.2x2.5mm | 1 | Y1 |
