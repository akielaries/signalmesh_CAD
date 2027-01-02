# fab readiness: BACKPLANE

| check | state |
|---|---|
| DRC errors (excluding unconnected) | 0 |
| unconnected (DRC report, capped at 499) | 0 |
| dangling vias / track ends (leftovers to clean before fab) | 0 |
| BOM lines / parts | 47 / 149 |
| parts without an LCSC number | 1 in 1 lines |
| placed parts top / bottom | 152 / 0 |
| copper layers in gerbers | 4 (F.Cu, In1.Cu, In2.Cu, B.Cu) |

Rotations in the CPL are KiCad's; JLCPCB applies per-part corrections for some packages, so check their preview before ordering. Both sides are populated, so assembly is double-sided.

## BOM lines without an LCSC number

| value | footprint | qty | refs |
|---|---|---|---|
| 5A | Fuse_1812_4532Metric | 1 | F1 |
