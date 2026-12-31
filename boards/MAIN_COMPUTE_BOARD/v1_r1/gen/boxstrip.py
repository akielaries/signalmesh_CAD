import sys, pcbnew
# boxstrip.py in out x0 y0 x1 y1 net,net: remove copper of the named nets that touches the box
b = pcbnew.LoadBoard(sys.argv[1]); x0, y0, x1, y1 = map(float, sys.argv[3:7]); nets = set(sys.argv[7].split(',')); mm = pcbnew.ToMM; n = 0
inb = lambda p: x0 <= mm(p.x) <= x1 and y0 <= mm(p.y) <= y1
for t in list(b.GetTracks()):
    if t.GetNetname().split('/')[-1] in nets and (inb(t.GetStart()) or inb(t.GetEnd())):
        b.Remove(t); n += 1
pcbnew.SaveBoard(sys.argv[2], b); print('removed', n)
