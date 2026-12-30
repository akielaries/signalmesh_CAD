import collections, gc, os, sys, pcbnew
# remove every track and via of the named nets (rip-all mode rebuilds them from their pads)
gc.disable(); gone = []
b = pcbnew.LoadBoard(sys.argv[1]); nets = set(sys.argv[3].split(',')); n = collections.Counter()
for t in list(b.GetTracks()):
    s = t.GetNetname().split('/')[-1]
    if s in nets: n[s] += 1; b.Remove(t); gone.append(t)
b.Save(sys.argv[2]); print('removed', dict(n)); sys.stdout.flush(); os._exit(0)
