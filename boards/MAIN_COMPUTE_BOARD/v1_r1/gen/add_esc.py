import gc, os, sys, pcbnew
# restore the two escape rule areas the design rules refer to (STM32_ESC, FPGA_ESC); they were lost from the
# board in november. shapes are the ones from git history. they allow everything; they only switch on the
# 0.09 mm escape rules of the .kicad_dru
gc.disable()
b = pcbnew.LoadBoard(sys.argv[1]); FM = pcbnew.FromMM
have = {z.GetZoneName() for z in b.Zones()}
AREAS = {'STM32_ESC': [(146.955, 87.955), (169.045, 87.955), (169.045, 110.045), (146.955, 110.045)],
         'FPGA_ESC': [(134.5, 79.5), (138, 79.5), (138, 108), (122, 108), (122, 104.5), (134.5, 104.5)]}
for name, pts in AREAS.items():
    if name in have: continue
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name)
    z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in b.GetEnabledLayers().CuStack(): ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(FM(x), FM(y))
    b.Add(z); print('added rule area', name)
b.Save(sys.argv[2]); sys.stdout.flush(); os._exit(0)
