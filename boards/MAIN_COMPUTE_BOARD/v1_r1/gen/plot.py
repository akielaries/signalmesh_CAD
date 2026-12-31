import sys, math, pcbnew
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
# region picture: one panel per layer, tracks at true width, pads, vias, short net labels
b = pcbnew.LoadBoard(sys.argv[1]); x0, y0, x1, y1 = map(float, sys.argv[2:6]); out = sys.argv[6]
layers = sys.argv[7].split(',') if len(sys.argv) > 7 else ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu']
hl = set(sys.argv[8].split(',')) if len(sys.argv) > 8 else set()
mm = pcbnew.ToMM; sh = lambda n: n.split('/')[-1]
W = x1 - x0; H = y1 - y0; n = len(layers); cols = 2 if n > 1 else 1; rows = (n + cols - 1) // cols
sc = min(14.0 / W, 12.0 / H)
fig, axs = plt.subplots(rows, cols, figsize=(W * sc * cols, H * sc * rows), squeeze=False)
def col(net):
    if net in hl: return 'red'
    if net.startswith('GND'): return '#888888'
    if net.startswith('+') or 'V' in net and net[0] in '+P': return '#c08000'
    h = hash(net) % 360
    import colorsys; r, g, bl = colorsys.hsv_to_rgb(h / 360, 0.75, 0.7); return (r, g, bl)
for k, ly in enumerate(layers):
    ax = axs[k // cols][k % cols]; ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect('equal'); ax.set_title(ly, fontsize=9)
    ax.set_xticks([x0 + i for i in range(int(W) + 1)]); ax.set_yticks([y0 + i for i in range(int(H) + 1)]); ax.tick_params(labelsize=5); ax.grid(True, lw=0.2, color='#cccccc')
    pts = ax.transData.transform([(0, 0), (1, 0)]); ppmm = (pts[1][0] - pts[0][0]) * 72.0 / fig.dpi
    seen = {}
    for t in b.GetTracks():
        net = sh(t.GetNetname())
        if t.Type() == pcbnew.PCB_VIA_T:
            x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
            if x0 - 1 < x < x1 + 1 and y0 - 1 < y < y1 + 1:
                ax.add_patch(Circle((x, y), mm(t.GetWidth(pcbnew.F_Cu)) / 2, fc='none', ec=col(net), lw=0.8))
                ax.text(x, y, net[-6:], fontsize=2.6, ha='center', va='center')
            continue
        if t.GetLayerName() != ly: continue
        ax_, ay, bx, by = mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y)
        if max(ax_, bx) < x0 or min(ax_, bx) > x1 or max(ay, by) < y0 or min(ay, by) > y1: continue
        ax.plot([ax_, bx], [ay, by], color=col(net), lw=mm(t.GetWidth()) * ppmm, solid_capstyle='round', alpha=0.85)
        L = math.hypot(bx - ax_, by - ay)
        if L > 0.8 and seen.get(net, 0) < 3:
            mx, my = (ax_ + bx) / 2, (ay + by) / 2
            if x0 < mx < x1 and y0 < my < y1: ax.text(mx, my, net, fontsize=3, ha='center', va='center', rotation=0, color='black'); seen[net] = seen.get(net, 0) + 1
    for f in b.GetFootprints():
        for p in f.Pads():
            if not p.IsOnLayer(b.GetLayerID(ly)): continue
            bb = p.GetBoundingBox(); a, c, w, h = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetWidth()), mm(bb.GetHeight())
            if a > x1 or a + w < x0 or c > y1 or c + h < y0: continue
            net = sh(p.GetNetname())
            lyid = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            if p.GetShape(lyid) == pcbnew.PAD_SHAPE_CIRCLE: ax.add_patch(Circle((a + w / 2, c + h / 2), w / 2, fc=col(net), ec='none', alpha=0.45))
            else: ax.add_patch(Rectangle((a, c), w, h, fc=col(net), ec='none', alpha=0.45))
            ax.text(a + w / 2, c + h / 2, (f.GetReference() + '.' + p.GetNumber() + '\n' + net[-9:]), fontsize=2.6, ha='center', va='center')
fig.tight_layout(); fig.savefig(out, dpi=220)
