import sys, re, pcbnew
# slot feeds: every 1.0 mm Sn_VBUS segment (shunt to the six power pins) goes to the given width
b = pcbnew.LoadBoard(sys.argv[1]); w = float(sys.argv[3]); n = 0
for t in b.GetTracks():
    if t.Type() != pcbnew.PCB_VIA_T and re.fullmatch(r'S[0-5]_VBUS', t.GetNetname()) and abs(pcbnew.ToMM(t.GetWidth()) - 1.0) < 1e-6:
        t.SetWidth(pcbnew.FromMM(w)); n += 1
b.Save(sys.argv[2]); print('widened', n, 'segments to', w)
