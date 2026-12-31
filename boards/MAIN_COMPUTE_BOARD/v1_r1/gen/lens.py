import sys, re, collections, pcbnew
# lens.py board regex: routed length per net
b = pcbnew.LoadBoard(sys.argv[1]); rx = re.compile(sys.argv[2]); L = collections.Counter(); V = collections.Counter()
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]
    if not rx.search(n): continue
    if t.Type() == pcbnew.PCB_VIA_T: V[n] += 1
    else: L[n] += pcbnew.ToMM(t.GetLength())
for n in sorted(L): print('%-14s %7.2f mm  %d vias' % (n, L[n], V[n]))
