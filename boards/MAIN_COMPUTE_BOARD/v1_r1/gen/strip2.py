import collections, gc, json, os, re, sys, pcbnew
gc.disable(); gone = []
# remove today's router copper of the named nets only (anything of theirs that is not in the reference dump)
b = pcbnew.LoadBoard(sys.argv[1]); old = collections.Counter(tuple(k) for k in json.load(open(sys.argv[2]))); nets = set(sys.argv[4].split(','))
key = lambda t: (t.GetClass(), t.GetNetname(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                 t.GetWidth(pcbnew.F_Cu) if t.GetClass() == 'PCB_VIA' else t.GetWidth(), t.GetDrill() if t.GetClass() == 'PCB_VIA' else 0)
n = collections.Counter()
for t in list(b.GetTracks()):
    k = key(t)
    if old[k] > 0: old[k] -= 1; continue
    s = t.GetNetname().split('/')[-1]
    if s in nets: n[s] += 1; b.Remove(t); gone.append(t)
b.Save(sys.argv[3]); print('removed', dict(n)); sys.stdout.flush(); os._exit(0)
