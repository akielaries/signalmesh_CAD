import sys, pcbnew, json
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
# fan-out picture: balls coloured by state, kept vias grey, new signal vias white
b = pcbnew.LoadBoard(sys.argv[1]); ref = sys.argv[3]; mm = pcbnew.ToMM
strip = set(json.load(open('/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD/v1_r1/gen/strip_nets.json')))
f = b.FindFootprintByReference(ref); pads = list(f.Pads())
xs = [mm(p.GetPosition().x) for p in pads]; ys = [mm(p.GetPosition().y) for p in pads]
X0, X1, Y0, Y1 = min(xs) - 1.5, max(xs) + 1.5, min(ys) - 1.5, max(ys) + 1.5
fig, ax = plt.subplots(figsize=(15, 15 * (Y1 - Y0) / (X1 - X0))); ax.set_facecolor('#101418'); sc = 15 * 72 / (X1 - X0)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != pcbnew.F_Cu: continue
    s, e = t.GetStart(), t.GetEnd()
    ax.plot([mm(s.x), mm(e.x)], [mm(s.y), mm(e.y)], color='#ffd24d' if t.GetNetname() in strip else '#7a3030', lw=mm(t.GetWidth()) * sc, solid_capstyle='round')
for p in pads:
    n = p.GetNetname(); c = '#2f6fd0' if n in strip else ('#444' if (n == 'GND' or 'unconnected' in n or not n) else '#8a5a2a')
    q = p.GetPosition(); ax.add_patch(Circle((mm(q.x), mm(q.y)), mm(p.GetSize().x) / 2, color=c))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        q = t.GetPosition(); ax.add_patch(Circle((mm(q.x), mm(q.y)), mm(t.GetWidth(pcbnew.F_Cu)) / 2, color='#ffffff' if t.GetNetname() in strip else '#777', zorder=3))
ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect('equal')
ax.set_title(ref + ': blue = signal ball to route, white = new fan-out via, grey = kept via, brown = power/kept ball', color='w')
fig.savefig(sys.argv[2], dpi=60, bbox_inches='tight', facecolor='#101418')
