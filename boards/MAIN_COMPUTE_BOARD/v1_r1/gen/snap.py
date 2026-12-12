import glob
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pcbnew

# montage snapshot: whole-board picture (copper by layer, part outlines, open connections count in the
# title) saved as the next numbered png in the montage folder, same framing every time so the pictures
# can be flipped through. usage: snap.py <board 10.0 format> <label> [drc.json] [montage dir]
PCB, LABEL = sys.argv[1], sys.argv[2]
DRC = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None
OUT = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'checkpoints', 'montage')
os.makedirs(OUT, exist_ok=True)
MM = 1e6
b = pcbnew.LoadBoard(PCB)
COL = {pcbnew.B_Cu: '#4a90d9', pcbnew.In5_Cu: '#3aa655', pcbnew.In2_Cu: '#e0a030', pcbnew.F_Cu: '#d0453a'}
fig, ax = plt.subplots(figsize=(19.2, 12))
fig.patch.set_facecolor('#101418')
ax.set_facecolor('#101418')
ts = b.Tracks()
for ly in (pcbnew.B_Cu, pcbnew.In5_Cu, pcbnew.In2_Cu, pcbnew.F_Cu):
    xs, ys = [], []
    for i in range(len(ts)):
        t = ts[i]
        if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == ly:
            xs += [t.GetStart().x / MM, t.GetEnd().x / MM, None]
            ys += [t.GetStart().y / MM, t.GetEnd().y / MM, None]
    ax.plot(xs, ys, color=COL[ly], lw=0.7, alpha=0.9, label=b.GetLayerName(ly))
vx = [ts[i].GetPosition().x / MM for i in range(len(ts)) if ts[i].GetClass() == 'PCB_VIA']
vy = [ts[i].GetPosition().y / MM for i in range(len(ts)) if ts[i].GetClass() == 'PCB_VIA']
ax.scatter(vx, vy, s=1.2, color='#c8c8c8', linewidths=0)
for f in b.Footprints():
    c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    big = bb.GetWidth() / MM * bb.GetHeight() / MM > 30
    ax.add_patch(Rectangle((bb.GetLeft() / MM, bb.GetTop() / MM), bb.GetWidth() / MM, bb.GetHeight() / MM, fill=False,
                           ec='#8090a0' if f.IsFlipped() else '#e8e8e8', lw=0.9 if big else 0.35, ls='--' if f.IsFlipped() else '-'))
    if big:
        ax.text(bb.GetLeft() / MM + 0.4, bb.GetTop() / MM + 2.0, f.GetReference(), color='#ffffff', fontsize=8)
e = b.GetBoardEdgesBoundingBox()
ax.add_patch(Rectangle((e.GetLeft() / MM, e.GetTop() / MM), e.GetWidth() / MM, e.GetHeight() / MM, fill=False, ec='#f0e060', lw=1.2))
title = LABEL
if DRC:
    import json
    d = json.load(open(DRC))
    for u in d['unconnected_items']:
        p, q = u['items'][0]['pos'], u['items'][1]['pos']
        ax.plot([p['x'], q['x']], [p['y'], q['y']], color='#ffffff', lw=0.35, alpha=0.55)
    title += '   |   open connections: %d' % len(d['unconnected_items'])
ax.set_xlim(e.GetLeft() / MM - 3, e.GetRight() / MM + 3)
ax.set_ylim(e.GetBottom() / MM + 3, e.GetTop() / MM - 3)
ax.set_aspect('equal')
ax.axis('off')
leg = ax.legend(loc='lower left', fontsize=8, facecolor='#101418', edgecolor='#405060', labelcolor='#ffffff')
n = 1 + max([int(re.match(r'(\d+)_', os.path.basename(p)).group(1)) for p in glob.glob(os.path.join(OUT, '[0-9]*_*.png'))] or [0])
ax.set_title('%03d  %s' % (n, title), color='#ffffff', fontsize=13, loc='left')
name = os.path.join(OUT, '%03d_%s.png' % (n, re.sub(r'[^a-z0-9]+', '_', LABEL.lower()).strip('_')[:60]))
fig.savefig(name, dpi=100, facecolor=fig.get_facecolor(), bbox_inches='tight')
print(os.path.abspath(name))
