import sys
import pcbnew
# hand_c31.py <in> <out>: tidy the +1v8 and +5v copper around the buck converters near c31
# +1v8: drop the in2 fork and staircase between vias that the in5 pour already joins, c32 feed to 0.4,
#       sense line to 0.2
# +5v: join c8 and c9 to the l1 pad on f.cu, drop the in2 blob and links, restart the west line to c25
#      from the via column at one width, via column at one size
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
sh = lambda n: n.split('/')[-1]
TR = [(t, sh(t.GetNetname()), t.GetLayerName(), t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM, t.GetEnd().x, t.GetEnd().y) for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
# read before any removal: pcbnew hands back untyped points afterwards
PAD = {(f.GetReference(), p.GetNumber()): (p.GetPosition().x, p.GetPosition().y) for f in b.GetFootprints() if f.GetReference() in ('L1', 'C8', 'C9') for p in f.Pads()}
VI = [(t, sh(t.GetNetname()), t.GetPosition().x, t.GetPosition().y) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
net = {n: next(t.GetNet() for t, m, *_ in TR if m == n) for n in ('+1V8', '+5V')}
inb = lambda x, y, bx: bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]
log = []


def each(n, ly, bx):
    return [r for r in TR if r[1] == n and r[2] == ly and inb(r[3], r[4], bx) and inb(r[5], r[6], bx)]


def rm(n, ly, bx):
    for r in each(n, ly, bx):
        b.Remove(r[0]); TR.remove(r); log.append(('rm', n, ly, r[3:7]))


def width(n, ly, bx, w):
    for r in each(n, ly, bx):
        r[0].SetWidth(int(w * MM)); log.append(('w', n, ly, r[3:7], w))


def add(n, ly, w, pts):
    for a, z in zip(pts, pts[1:]):
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(pcbnew.VECTOR2I(int(round(a[0])), int(round(a[1])))); s.SetEnd(pcbnew.VECTOR2I(int(round(z[0])), int(round(z[1]))))
        s.SetWidth(int(w * MM)); s.SetLayer(b.GetLayerID(ly)); s.SetNet(net[n]); b.Add(s)
        log.append(('add', n, ly, a[0] / MM, a[1] / MM, z[0] / MM, z[1] / MM, w))


def via(n, x, y):
    return next((v for v in VI if v[1] == n and abs(v[2] / MM - x) < 0.01 and abs(v[3] / MM - y) < 0.01))


# +1v8 fork and staircase: c33 via, feedback via and l5 via are all in the in5 pour
rm('+1V8', 'In2.Cu', (101.4, 106.1, 105.4, 111.35))
# c32 feed from the l5 via
width('+1V8', 'In2.Cu', (103.1, 111.25, 105.4, 114.8), 0.4)
# sense line
width('+1V8', 'In2.Cu', (99.8, 111.5, 103.95, 114.65), 0.2)
sv = via('+1V8', 99.881, 114.594)
fs = [r for r in TR if r[1] == '+1V8' and r[2] == 'F.Cu' and abs(r[5] - 99.531) < 0.01 and abs(r[6] - 114.594) < 0.01]
if fs and abs(fs[0][7] - sv[2]) > 1000:
    add('+1V8', 'F.Cu', 0.15, [(fs[0][7], fs[0][8]), (sv[2], sv[3])])
# +5v in2: blob at l1, links to c8 and c9, old start of the west line
rm('+5V', 'In2.Cu', (97.7, 117.4, 98.6, 119.05))
rm('+5V', 'In2.Cu', (98.5, 116.9, 101.4, 119.8))
rm('+5V', 'In2.Cu', (94.9, 118.9, 98.6, 120.6))
v3 = via('+5V', 97.75, 118.25); v2 = via('+5V', 97.75, 117.5); v1 = via('+5V', 97.75, 116.75)
c25 = via('+5V', 93.49, 121.983)
j = [r for r in TR if r[1] == '+5V' and r[2] == 'In2.Cu' and abs(r[3] - 93.49) < 0.01 and abs(r[4] - 121.983) < 0.01 and abs(r[5] - 94.981) < 0.01]
b.Remove(j[0][0]); TR.remove(j[0])
d = c25[3] - v3[3]
add('+5V', 'In2.Cu', 0.25, [(v3[2], v3[3]), (c25[2] + d, v3[3]), (c25[2], c25[3])])
add('+5V', 'In2.Cu', 0.4, [(v2[2], v2[3]), (v3[2], v3[3])])
width('+5V', 'In2.Cu', (91.0, 121.9, 93.6, 122.8), 0.25)
# +5v f.cu: output caps straight onto the inductor pad
p2 = PAD[('L1', '2')]
for ref in ('C8', 'C9'):
    c = PAD[(ref, '1')]
    add('+5V', 'F.Cu', 1.0, [(p2[0], c[1]), (c[0], c[1])])
rm('+5V', 'F.Cu', (100.4, 119.1, 101.2, 119.9))
c9 = PAD[('C9', '1')]
c9v = via('+5V', 101.05, 119.75)
add('+5V', 'F.Cu', 0.6, [(c9[0], c9[1]), (c9v[2], c9v[3])])
for v in (v1, v2, v3):
    v[0].SetWidth(pcbnew.F_Cu, 600000); v[0].SetDrill(300000)
pcbnew.SaveBoard(sys.argv[2], b)
for l in log:
    print('HAND', l)
