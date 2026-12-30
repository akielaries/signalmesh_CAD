import gc, math, os, sys
sys.path.insert(0, '.')
import pcbnew
from rt import RT
# fpga south row, hand plan: the pmod exits that cut diagonally under the bottom-row balls are re-laid as
# straight parallel lanes on the front, one per ball, 0.5 mm apart, ending just outside the courtyard.
# PMODA_IO2, PMODA_IO3 and PMODB_IO2 are rebuilt from scratch; PMODB_IO1 keeps only its ball fan-out
gc.disable(); gone = []
src, out = sys.argv[1:3]
r = RT(src); mm = pcbnew.ToMM
RIP = {'PMODA_IO2', 'PMODA_IO3', 'PMODB_IO2', 'PMODA_IO5'}
keep1 = lambda x, y: math.hypot(x - 125.5, y - 101.5) < 0.8          # PMODB_IO1 fan-out at ball AA15
for t in list(r.b.GetTracks()):
    n = t.GetNetname().split('/')[-1]
    if n in RIP or (n == 'PMODB_IO1' and not (keep1(mm(t.GetStart().x), mm(t.GetStart().y)) and keep1(mm(t.GetEnd().x), mm(t.GetEnd().y)))):
        r.b.Remove(t); gone.append(t)
r.tr = [t for t in r.tr if not (t[6] in RIP or (t[6] == 'PMODB_IO1' and not (keep1(t[1], t[2]) and keep1(t[3], t[4]))))]
r.vi = [v for v in r.vi if not (v[3] in RIP or (v[3] == 'PMODB_IO1' and not keep1(v[0], v[1])))]
Y = 104.9
LANES = [('PMODA_IO6', [(123.5, 102.5), (123.5, Y)]),
         ('PMODB_IO2', [(124.5, 101.5), (124.0, 102.0), (124.0, Y)]),
         ('PMODA_IO8', [(125.5, 102.5), (125.5, Y)]),
         ('PMODA_IO2', [(126.5, 101.5), (126.0, 102.0), (126.0, Y)]),
         ('PMODA_IO5', [(126.5, 102.5), (126.5, Y)]),
         ('PMODA_IO3', [(126.5, 100.5), (127.0, 101.0), (127.0, Y)])]
for net, pts in LANES: r.path(net, 'F.Cu', 0.1, pts, 0.09)
print('complaints', len(r.bad))
for b in r.bad[:12]: print('  ', b[:170])
pcbnew.ZONE_FILLER(r.b).Fill(r.b.Zones()); pcbnew.SaveBoard(out, r.b); sys.stdout.flush(); os._exit(0)
