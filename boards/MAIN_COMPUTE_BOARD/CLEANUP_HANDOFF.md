# MAIN_COMPUTE_BOARD cleanup handoff (written 2026-12-31 18:55)

Goal: the board is functionally correct (0 unconnected, schematic parity 0). It was
closed by a congestion autorouter and still looks like it. The job now is to make it
look hand-designed without breaking connectivity.

## 1. Where things are

- Repo: /home/akiel/trunk/pub/signalmesh_CAD (remote akielaries/signalmesh_CAD)
- Board: boards/MAIN_COMPUTE_BOARD/v1_r1/MAIN_COMPUTE_BOARD.kicad_pcb
  (STM32H755 U11, XC7A100T U100, DDR3 U21, USB PHY U13, ETH switch U17 on B.Cu,
  flash U18, 8 layers)
- Tools: boards/MAIN_COMPUTE_BOARD/v1_r1/gen/ (about 440 scripts, many uncommitted)
- Backups: boards/MAIN_COMPUTE_BOARD/checkpoints/ (NOT v1_r1/checkpoints)
- Montage snapshots: checkpoints/montage/NNN_label.png, made with
  `gen/snap.py <board> "<label>"`; last is 074, next is 075
- Other boards: BACKPLANE (hand-edited by the owner, edit in place only, never
  regenerate), AUDIO_BOARD, AUDIO_CTRL, OSC_CTRL, APM

## 2. KiCad setup

- The owner runs their own KiCad 10.0.8 build at /home/akiel/opt/kicad-10.0-multi
  (source /home/akiel/trunk/OSS/kicad-source-mirror, branch akiel/multi-trace).
  It adds an interactive "route multiple tracks" tool: select several pads, vias or
  track ends and one drag lays a parallel bundle. GUI only, no script entry.
- The board file is plain KiCad 10.0 format (20260206). System `kicad-cli` and the
  pcbnew Python in `~/.venvs/mcb/bin/python` read it directly. Check
  `grep -m1 "(version"` in case that changes.
- DRC: `kicad-cli pcb drc --refill-zones --schematic-parity --all-track-errors
  --format json`. It needs the .kicad_pro, .kicad_dru, .kicad_sch files, the
  .kicad_sym and sym-lib-table beside the board copy.
- Teardrops are switched on per via and pad but only drawn by a zone refill in the
  GUI (press B). There is no Python or CLI way to store the shapes.

## 3. Hard rules from the owner

- Never commit, stage or stash. The owner does all git.
- Traces at 0, 45 or 90 degrees only.
- Never write the board while KiCad has it open. Check right before every write:
  `ls -a <board dir> | grep lck` (lock files are named `~MAIN_COMPUTE_BOARD.kicad_pcb.lck`)
  and `pgrep -x "kicad|pcbnew|eeschema"`. If open, write
  `MAIN_COMPUTE_BOARD.next.kicad_pcb` beside it and say so.
- The owner edits between installs. Always diff the repo board against the last
  installed copy first and take theirs as the new base.
- Back up to checkpoints/ before every install. One board writer at a time.
- Saving through pcbnew Python rewrites the .kicad_pro: work in a scratch dir, copy
  the repo .kicad_pro back before every DRC, never copy a scratch .kicad_pro into
  the repo.
- Do not remove or re-route the owner's hand-laid copper unless asked.
- Compute board stays at 8 layers. The STM32-FPGA FMC bus stays 32-bit.
- Do not straighten or re-space true coupled pairs (GTP, MEZZ_DP, GBTCLK, USB).
- The owner does length matching. Do not length-tune.
- Do not ask for permission mid-task; make the call and report afterwards. Short,
  plain ASCII replies. Be frank about failures.
- Looks matter as much as DRC: render the area and check it before installing.

## 4. Design rules that matter for cleanup

- Signal layers: F, In2, In5, B. Planes: GND on In1, In3, In6; +3V3/+1V35/+1V0 on
  In4; +1V8/+1V0 pours on In5; GND pours on F (GND_F) and B (GND_B); +12V on B;
  +12V_JACK on F; VTT_DDR on F/B; a small +5V pour on In2 under the buck converters.
- Inside the U100/U21/U11 courtyards and the FPGA_ESC / STM32_ESC rule areas:
  0.09 mm width and clearance. Outside: 0.127 (0.137 most classes).
- SE50 and DDR classes: width 0.12 to 0.135. DIFF100: 0.089 to 0.10 inner,
  0.095 to 0.105 outer. USB90: 0.105 to 0.115.
- Vias 0.4/0.2 in ball fields, 0.45/0.2 elsewhere. Hole clearance 0.2.
- Known rule conflicts left alone: the owner's ETH_TX pair is 0.2 wide / 0.3 gap
  against DIFF100; the USB90 gap rule conflicts with the class clearance.

## 5. Working pattern that has held up

1. Copy the repo board to a scratch dir with the pro, dru, sch, sym files.
2. DRC that copy and keep the JSON as the reference.
3. Run one tool. Each tool writes a changes JSON.
4. DRC again, compare against the reference by violation type and items.
5. Ban or step down every change near a new violation, rerun, until nothing new.
6. Every removal is kept only if the unconnected count does not rise:
   `pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity();
   b.GetConnectivity().GetUnconnectedCount(False)`
7. Render changed spots, then gated install, then snapshot.

Pitfalls:
- After ZONE_FILLER.Fill, objects from b.GetTracks() can come back untyped: collect
  the data and typed references before the fill.
- Loading several boards in one Python process breaks iteration: one board per process.
- pcbnew prints noise: filter tool output with `grep -a`.
- Editing objects from `footprint.Models()` does not persist; patch the file text.
- The in-script unconnected count differs from the DRC one; trust DRC.
- zsh aborts on unmatched globs; use absolute paths.

## 6. Tools written in the last session (all in gen/)

The driver scripts `install.py` and `cdrc.sh` have the old scratch path hard-coded
and must be edited before use.

- `dumpk.py <board> <out.json>`: item dump for diffing two boards
- `cdrc.sh <dir> <ref.json> [n]`: DRC a scratch dir, print only new violations
- `install.py <new> <expected current> <backup name>`: gated install with backup
- `plot.py <board> x0 y0 x1 y1 out.png [layers] [nets]`: region render (no zones)
- `trim2.py`: cut dangling tracks back to the last junction
- `vstubs_all.py`: remove vias that join nothing
- `loops.py <board> [apply]`: loops on signal nets (skips power nets)
- `multi.py` / `multifix.py`: via pairs joined on more than one layer, tracks on
  plane layers
- `tidy3.py`: tracks lying inside a wider same-net track, do-nothing vias
- `chamfer.py`, `acute.py`: 45 degree corners
- `wsurvey.py`, `wnorm.py`, `wstep.py`: one width per run, with DRC step-down
- `pwrnorm.py`, `pwrwide.py`, `w12.py`, `vadd.py`: power widths and parallel vias
- `viaoff.py`: move vias out of two-pad passive pads
- `stitch.py`, `addgnd.py`, `p5.py`: ground stitching, F/B ground pours, local pour
- `therm.py`, `tear.py`, `tearoff.py`: solid pad connections, teardrop switches
- `wroute.py`: small grid router for one wide track, pad or `xy:x,y,layer` ends
- `busaudit.py`, `corridor.py`: how bundled each bus is; free corridor per layer
- Older: `smooth2.py`, `tidy2.py`, `dedup.py`, `fixacute.py`, `ugly.py`,
  `pf.py` + `astar.c` (region re-router), `snet.py` (single-net router)

## 7. Done so far (2026-12-31)

- 0 unconnected, 0 dangling ends, 0 loops on signal nets, 0 starved thermals.
- GND pours on F and B, 131 stitching vias, about 540 GND stubs removed.
- 97 vias moved out of passive pads (about 130 remain, mostly under BGAs).
- Power tracks one width per run; +12V_JACK In2 trunk set to 1.0 mm by the owner.
- 113 signal runs made one width, 65 reduced to one neck at the escape area.
- About 150 redundant multi-layer segments removed, 49 of them on plane layers.
- U18 3D model fixed. Teardrops enabled (not yet drawn).
- Last DRC totals: clearance 75, hole_clearance 4, courtyards_overlap 11,
  track_width 47, diff_pair_gap 136, silk_edge 6, text 7. All pre-existing.

## 8. What the owner still sees (their words, 2026-12-31 18:50, board being edited)

Screenshots are in /home/akiel/Pictures/Screenshots/, names
"Screenshot From 2026-12-31 HH-MM-SS.png".

- "lots of staircases" (18-08-00): around F1, D1, J19 on F.Cu. A thin net runs
  straight down between the fuse parts, then jogs in several short steps into the
  SFP connector rows.
- "the render of our layer strip is weird": the LAYER_MARK area / layer-number
  strip at the top edge (visible as "1 2 3 4 5 6 7 8" copper). Not looked at yet.
- "the 5V and 1v8 lines are weird" (18-45-29): In2 near C31 and the buck
  converters. A +1V8 track forks into two short prongs to two vias 1 mm apart, then
  steps down in short jogs; +5V has a fat blob with a via in it joined to a thinner
  run; a +1V8 diagonal ends on a via then restarts thinner.
- "connections that don't actually connect/line up 100%": track ends that touch a
  via or another track by overlap, not at the centre. Detect: end point within
  copper of a same-net item but more than a few microns from its centre or axis.
  `hand1.py` shows two fixed by hand (FMC_A13, ETH_MDC).
- "traces that are skinny then wide for no reason": `wsurvey.py` still lists 178
  joints on signals (mostly the single escape necks and pairs) and 6 on power.
  Width changes at vias and pads are not counted by it and should be.
- "staircases/squiggles": runs of 3 or more short alternating segments. `smooth2.py`
  handles unbranched runs; it skips pairs and anything where DRC objects.
- "vias that are placed, then more vias for the same net right next to it": 11
  same-net via pairs under 1 mm apart joined on two layers (`multi.py`), plus 20
  clusters of 3 or more (STM32 field, decoupling, my own parallel power vias).
- "bunch of vias in thick traces": vias inside power tracks wider than the via.
- "some roundabouts" (18-48-02): a pair on In5 or B that leaves the FPGA, climbs to
  the top of the board, runs 40 mm east, then comes down to J21. It is a coupled
  pair with a tuning bump, so it was never touched.
- "little patches of copper" (18-49-07): near J14, In2. Short thick stubs that start
  and end at vias 1 to 2 mm apart, at right angles to each other, not part of any
  lane. These are layer hops left by the autorouter: two vias and a 1.5 mm track
  where the net could have stayed on one layer.

## 9. Structural findings

- Only 5 to 14 percent of any bus's track length runs beside another net of the
  same bus (FMC_D 14, FMC_A 12, ULPI 5, BP 3). Each net was routed alone.
- No layer has a free 8-lane corridor for the PMOD lines into U100; In2 fits 4.
  The PMOD balls are in a different order from the resistor row R147 to R154.
- Real bundles need FPGA pin swaps (schematic change, owner's decision) plus a
  per-bus re-route: lay the bundle, strip the nets in the way, re-route those.
- No layer has a preferred direction. Worst areas: right of U100 and above U11
  (J20, J25, U201); the buck-converter corner left of U21; around U17 and U20.
- Suggested order: FMC bus first (no swaps needed, already half-bundled), then
  PMOD and BP, then the buck-converter corner.

## 10. Open items

- 16 track segments of +1V8 and +3V3_VDDA still on plane layers (In1, In3, In4);
  they are the only connection for some pad and need a real route.
- 139 via pairs joined by a track and also by their own net's pour (87 on +3V3).
- Two knots needing a hand redraw: +3V3 vias on B.Cu near (157, 76); 12V_PROT
  overlap on In2 near (71.5, 56).
- +12V_JACK necks at 0.6 mm near H4 and near (93, 55): 1.0 mm shorted to the GND
  mounting hole there.
- FPGA_RST_N (13 vias) and USBH_VBUS_EN (10 vias) need hand routes.
- TP21 to TP24 reference a missing Keystone 5015 3D model.
- Acute joints left inside pads (DDR_CAS_N, FB_3V3, PG_3V3) and at T-junctions.

## 11. Second session (2026-12-31 19:00 to 19:45)

Base was the owner's 18:56 save (their hand edits on SFP0, ETH, GTP2_TX, +1V8; ETH and
GTP2_TX pairs are now 0.2 mm wide by their choice, which adds about 100 track_width
flags). Five gated installs, backups in checkpoints/ as pre_snapends_1231,
pre_smooth_1231, pre_hops_1231, pre_pourdup_1231, pre_viagrow_1231,
pre_layermark_1231. Snapshots 075 to 078.

New or changed tools in gen/:
- `survey2.py <board> <out.json>`: counts off-centre ends, staircases, hops, close via
  pairs, vias in fat tracks, width changes at vias
- `cdrc2.sh <dir> <ref.json> <pro.orig> [n] [new.json]`: cdrc.sh without fixed paths,
  also counts new unconnected items and writes the positions for a ban list
- `install.py`: scratch dir now comes from env MCB_SCRATCH
- `snapends.py`: moves track ends onto via centres and track ends (300 done)
- `smooth2.py`: recovered from the old scratch dir; now takes SMOOTH_BANS,
  SMOOTH_KEEP, SMOOTH_LOG and tries straight-diagonal-straight shortcuts (97 runs,
  654 segments down to 476; DDR, pairs and the owner's newest copper excluded)
- `hopfix.py`: removes two-via hops when the other layer is free (only 2 were)
- `pourdup.py` + `viadang.py`: tracks that only join vias already joined by a pour,
  then the vias left doing nothing (27 and 27). Decide structurally and gate on the
  real DRC: the pcbnew unconnected count passed removals that opened 9 pads
- `viagrow.py`: vias inside a wider power track grown to the track width (16 of 22)
- `layermark.py`: inner-layer digits 5, 6, 7 of the layer strip were mirrored
- `rmat.py`: remove one via or track by net and position

DRC after the last install: 0 unconnected, parity 0, clearance 75, hole_clearance 4,
courtyards_overlap 11, track_width 148, diff_pair_gap 175, silk_edge 6, text 7.

Still open from section 8:
- 21 two-via hops are real bridges over a crossing track (list: survey2 `hop`); each
  needs the crossing net moved, so a local re-route with pf.py
- about 100 lone ends still off-centre (60 too short to retarget) and 164 end pairs
  that overlap; most are in power copper with branches
- 104 via pairs joined by track and pour remain: 33 groups touch an SMD pad, so the
  track is the pad connection and only part of it is spare
- 9 power vias could not grow (neighbours too close); 123 same-net power via pairs
  under 1 mm remain
- the In2 +1V8 / +5V area near C31 was left alone because the owner was editing +1V8
- FMC_A3 and a few FPGA-edge runs are 0.1 mm wide for millimetres outside the escape
  area (DRC does not flag them); they should be 0.127

## 12. Hops and the J14 +3V3 piece (2026-12-31 19:35 to 20:15)

- The T-shaped +3V3 piece on In2 near J14 was spare: all four of its vias sit in the
  In4 +3V3 plane and three of them joined nothing else. It had only been skipped by
  the 8 mm cap in pourdup.py. Removed with `POURDUP_MAX=20 POURDUP_BOX=115.5,58,126,69`,
  plus 4 idle vias. Backup pre_j14_3v3_1231.
- `hopdetour.py`: grid search (0.025 mm, 45 degree turns only) for a single-layer
  detour in place of a two-via hop; HOP_MERGE=1 carries the hop layer on to the net's
  next via instead; HOP_ANYW=1 allows different widths on the two sides; HOP_RATIO
  rejects detours much longer than the straight line. Footprint keep-outs (SFP cage)
  are not seen by it: check the DRC for items_not_allowed.
- `redraw.py`, `setw.py`: replace a net's tracks in a box by one polyline; one width
  for a net on a layer.
- Removed this round: STM32_DAC1_OUT1 (merged, one via fewer), CAN_TERM, QREV_G,
  ULPI_XO (detours, endings redrawn by hand so the track runs to the pad instead of
  to the old via spot). Backup pre_hops2_1231, snapshot 079.
- Left: hops that cross another track on the layer the net uses, with no free path
  within 5 mm at 0.1 mm clearance: FB_MGTAVCC, BP_RESET_N, BP_SYNC_CLK, I2C1_SCL,
  Net-(C256-Pad2), Net-(U24-AOUTL), Net-(U24-LRCK), PG_1V8, SWDIO (two), LSE_IN,
  HSE_IN, FPGA_IRQ1, FMC_A0, FPGA_INIT_B, FPGA_PROGRAM_B, FPGA_RST_N, ULPI_D4,
  SC_SWDIO, PMOD_IO0_F, USBH_VBUS_EN, ULPI_1V8A, ETH_P1AN, ETH2_CT_TX. Not tried by
  rule: DDR nets (5), SFP1_RD_P, USBH_DM, BP_CANH, SFP0_TX_DIS (owner's copper).
  Removing one of these means moving the crossing net, which only moves the hop.

## 13. +1V8 and +5V near C31 (2026-12-31, `gen/hand_c31.py`)

- +1V8 In2: the fork from the C33 and feedback vias and the staircase to the L5 via
  are removed; all three vias sit in the In5 pour P1V8_DECAP. The C32 via is south
  of that pour, so its In2 feed stays and is now 0.4 mm. Sense line to U6.14 is 0.2.
- +5V: C8.1 and C9.1 now join the L1.2 pad on F.Cu with 1.0 mm tracks (before, the
  output caps reached the inductor only through vias and 0.4 mm In2 tracks). In2
  blob and links removed; the west line to C25 / R5 starts at the third via of the
  column on the L1 pad and is 0.25 mm throughout; the three column vias are 0.6/0.3.
  4 idle vias removed.
- Stale teardrop zones can hide an idle via from the DRC (one on B.Cu did here):
  check what a via really touches before trusting via_dangling.
- Backup pre_c31_power_1231, snapshot 080.

## 14. FMC channel lanes, thin runs, power knots, USBH_VBUS_EN, +12V_JACK (2026-12-31 late)

Base was the owner's 20:50 save. Every install: 0 unconnected, parity 0, no new DRC items. Reference DRC for the
current board is ref15.json in the scratch dir (totals unchanged: clearance 75, hole_clearance 4, courtyards 11,
track_width 148, diff_pair_gap 175, silk_edge 6, text 7).

Installed, in order (backups in checkpoints/, snapshots 081-083):
- `gen/relane.py` on the channel between U100 and U11 (x 134.6-150, y 84-108, all four signal layers): 44 runs
  re-laid, bends 143 -> 100. it only removes jogs; it does not re-order or re-pitch lanes. backup pre_fmc_lanes_1231
  usage: `RELANE_CLR=0.1365 RELANE_ECLR=0.0895 RELANE_ESC=138.0,146.955 relane.py <in> <out> x0 y0 x1 y1 bans.json ch.json`
- `gen/thin.py`: 36 signal segments (60 mm) narrower than 0.127 outside the escape areas set to 0.127.
  GTP_RREF is skipped (`THIN_SKIP=GTP_RREF`, class DIFF100 wants 0.1). backup pre_thin_1231
- `gen/edits.py` + `gen/knots_1231.json`: +3V3 on B.Cu at C75 (one 0.4 mm run from the two plane vias into the pad,
  duplicate triangle and the 3 mm link to a third via removed with that via), C79 (one feed, one via, 0.2 mm),
  12V_PROT at Q1/H4 (In2 loop and F.Cu hook replaced by one 45 degree run each). backup pre_knots_1231
- `gen/usbh_vbus_en_1231.json`: USBH_VBUS_EN 10 -> 7 vias; one In2 diagonal from (173.625,113.565) to (157.6,129.59)
  replaces two layer hops, In5 runs straight to the via at (81.75,130.19). backup pre_usbh_vbus_1231
- `gen/jack12v_1231.json`: +12V_JACK F.Cu run from the H4 vias to F1 0.6 -> 0.8, In2 neck at (90.5-94.5, 58) 0.4 -> 0.6.
  backup pre_jack12v_1231

Tried and not done:
- FMC as true bundles: bus-side-by-side share barely moved (FMC_D 14 -> 16 %, FMC_ctl 7 -> 12 %, FMC_A 12 %).
  the lanes are interleaved with other nets and the ball order differs at both ends; needs pin swaps or a rip-up
  of the whole channel (see bus-bundling findings in section 11)
- FMC_A18 (5 vias, 72 mm), FMC_NBL2 (5 vias), FMC_D23: no free single-layer path on any layer (`gen/aroute.py`)
- FPGA_RST_N still 13 vias: the loop under U11 (P4 -> east -> back west on B.Cu y 90.8) has no free path on B, In2
  or In5 without ripping up neighbours; same for the R78 branch south of U100
- +12V_JACK: 1.0 mm does not fit on F.Cu past D1 pad 1 (0.8 used); In2 near J21 stays 0.6 because 1.0 shorts to
  the H4 hole pad at (187.8,57); the jack current still passes the 0.45 and 0.6 mm vias at (75.75,61.16) and
  (76.65,61.16), which is the real neck and needs more or larger vias (owner decision)
- USBH_VBUS_EN vias at (129.45,129.59) and (137.15,129.59): no In2 path between them

New tools: `gen/relane.py`, `gen/thin.py`, `gen/aroute.py` (one-track grid router, AROUTE_DRY=1 to only report,
AROUTE_POURS=0 on B.Cu because of the board-wide +12V pour), `gen/edits.py` (hand edit from a json spec in mm).

## 15. Owner said "reassign pins, move stuff, whatever" (2026-12-31 night)

Installed (0 unconnected, parity 0, no new DRC items; snapshot 084):
- `gen/jackvias_1231.json`: +12V_JACK layer change near H4 now has four 0.6/0.3 vias (one enlarged from 0.45, two
  added at (76.65,62.06) and (75.75,60.26)). backup pre_jackvias_1231
- `gen/rst_pinswap_1231.json`: FPGA_RST_N moved from U11.P4 (PH5) to U11.H1 (PI12). 13 -> 8 vias, the loop under U11
  is gone: H1 -> 1.5 mm on F.Cu -> via (159.8,91.05) -> B.Cu y 90.8 west. ULPI_D0 on In5 shifted from y 91.2 to 91.5
  to clear that via. STM32.kicad_sch: the FPGA_RST_N label moved to the PI12 pin, the no-connect to PH5
  (schematic backup checkpoints/pre_rst_swap_1231_STM32.kicad_sch). FIRMWARE: FPGA_RST_N is now PI12, not PH5.
  `gen/edits.py` learned padnet, addvia, setvia.

FMC findings (`fmcpath.py` in the scratch dir traces every FMC net ball to ball):
- 49 of 61 FMC nets already cross the channel on one layer with no via; the pin swaps of an earlier session
  (gen/fmcswap.py, fmc_swap.json) made the bus planar. D0-D15 are SelectMAP data and FMC_CLK needs a clock pin:
  those FPGA balls are fixed, so further swaps have little to give.
- `gen/nest.py` (re-lay through-lanes as nested bends on one corner line) works but changes almost nothing visible
  on In2/In5, which already read as a bus after relane; not installed.
- B.Cu is the untidy layer: only about 8 through-lanes, the rest are partial runs that end on channel vias.
- FMC_A18 and FMC_NBL2 (5 vias each): `gen/aroute.py` finds no single-layer path ball to ball on B, In2 or In5 at
  either clearance. the search dies inside the U100 field for A18 on B/In5 and north of U11 for the rest. they are
  the odd nets of an otherwise planar bus; fixing them means ripping up several neighbours by hand.
