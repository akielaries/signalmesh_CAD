import pcbnew, sys, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
# one-layer picture: lpic.py <board> <out.png> <layer> x0 y0 x1 y1 [nets to label, comma separated]
b = pcbnew.LoadBoard(sys.argv[1]); ly = sys.argv[3]; X0, Y0, X1, Y1 = map(float, sys.argv[4:8])
lab = set(sys.argv[8].split(',')) if len(sys.argv) > 8 else set()
s = b.FindFootprintByReference('U11'); sn = {p.GetNetname() for p in s.Pads()} - {'GND', ''}
fig, ax = plt.subplots(figsize=(17, 17 * (Y1 - Y0) / (X1 - X0)))
ax.set_facecolor('#101418')
for t in b.GetTracks():
    n = t.GetNetname()
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition(); x, y = p.x / 1e6, p.y / 1e6
        if X0 < x < X1 and Y0 < y < Y1:
            ax.add_patch(plt.Circle((x, y), t.GetWidth(pcbnew.F_Cu) / 2e6, color='#ffd000' if n in sn and not n.startswith('+') else '#888888', zorder=3))
    elif t.GetLayerName() == ly:
        a, e = t.GetStart(), t.GetEnd()
        if max(a.x, e.x) / 1e6 < X0 or min(a.x, e.x) / 1e6 > X1 or max(a.y, e.y) / 1e6 < Y0 or min(a.y, e.y) / 1e6 > Y1: continue
        c = '#40c0ff' if n in sn and not n.startswith('+') else '#ff5050'
        ax.plot([a.x / 1e6, e.x / 1e6], [a.y / 1e6, e.y / 1e6], color=c, lw=max(1.0, t.GetWidth() / 1e6 * 17 * 72 / (X1 - X0) * 0.9), solid_capstyle='round', zorder=2)
        if n.split('/')[-1] in lab:
            ax.text(a.x / 1e6, a.y / 1e6, n.split('/')[-1].replace('FMC_', ''), color='w', fontsize=6, zorder=5)
ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect('equal'); ax.grid(color='#333', lw=0.3)
fig.savefig(sys.argv[2], dpi=70, bbox_inches='tight')
