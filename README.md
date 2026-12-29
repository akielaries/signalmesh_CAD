# signalmesh CAD files
- KICAD schematic and PCB files
- renders of the schematics, PCB layers, and 3D view
- freeCAD render of the integrated signalmesh synthesizer

## layout

```
boards/<BOARD>/<vN_rM>/    one kicad project per version/revision
boards/_archive/           pre-split signalmesh v1-v4 dumps, not maintained
sim/                       spice + signal-integrity sim toolkit
docs/                      system-level pages: hierarchy, slot standard (pinout shared by every card)
tools/                     render, gallery, docs, and fmc parity scripts
3d_assembly/               freeCAD assembly
```

boards today: APM, AUDIO_BOARD, AUDIO_CTRL, BACKPLANE, MAIN_COMPUTE_BOARD, OSC_CTRL.

archived in `boards/_archive/` (not rendered): 7SDD, ACM, AFFM, COMPUTE_BOARD, FILTER_BOARD.

board docs: markdown in `boards/<BOARD>/<vN_rM>/docs/` is converted by
`tools/mddoc.py` and linked from that board's card on the github pages gallery. a board's
`index.md` (or `README.md`) is the page the card links to. system-level pages live in `docs/`;
the slot pinout picture and table are generated from `docs/slot_pins.csv` by `tools/slotpins.py`.

only the newest revision of each active board is rendered in ci. the allowlist
lives in `tools/render.sh` (`RENDER_BOARDS`) and doubles as the github actions
render matrix, so adding a board or bumping a revision is a one-line change.
