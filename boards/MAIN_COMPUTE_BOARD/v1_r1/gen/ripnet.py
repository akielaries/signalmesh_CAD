import sys

import pcbnew

# remove every track and via of the given nets (zones and pads stay), so an unfinished net can be routed again
# from scratch. usage: ripnet.py <in board> <out board> <net> [net ...]
SRC, DST = sys.argv[1:3]
names = set(sys.argv[3:])
b = pcbnew.LoadBoard(SRC)
gone = [t for t in b.Tracks() if t.GetNetname().split('/')[-1] in names or t.GetNetname() in names]
for t in gone:
    b.Remove(t)
b.Save(DST)
print('removed %d items' % len(gone))
