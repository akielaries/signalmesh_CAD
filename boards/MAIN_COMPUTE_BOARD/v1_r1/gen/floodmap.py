import json, sys
import numpy as np, scipy.ndimage as ndi
import pcbnew
from snet import Win, LAYERS
from rt import RT
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
mm = pcbnew.ToMM
r = RT(sys.argv[1]); r.circ = {}
for f in r.b.GetFootprints():
    for p in f.Pads():
        ly = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        if p.GetShape(ly) == pcbnew.PAD_SHAPE_CIRCLE:
            bb = p.GetBoundingBox(); r.circ[(f.GetReference() + '.' + p.GetNumber(), round(mm(bb.GetX()), 3), round(mm(bb.GetY()), 3))] = (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(ly).x) / 2)
box = (100, 78, 146, 147)
w = Win(r, box, {'unconnected-(U100A-IO_L11P_T1_SRCC_14-PadU20)', 'PMODA_IO5'}, {}, 0.127, [(50, 147.0, 190.8, 150.0)])
st = ndi.generate_binary_structure(2, 2)
def flood(x, y, ls):
    i, j = w.cell(x, y); reach = [np.zeros_like(w.tm[0]) for _ in range(4)]; free = [~t for t in w.tm]
    for l in ls: reach[l][j, i] = True; free[l][j, i] = True
    while True:
        n0 = sum(int(a.sum()) for a in reach)
        for l in range(4): reach[l] = ndi.binary_propagation(reach[l], structure=st, mask=free[l])
        vok = (reach[0] | reach[1] | reach[2] | reach[3]) & ~w.vm
        for l in range(4): reach[l] |= vok & free[l]
        if sum(int(a.sum()) for a in reach) == n0: return reach
A = flood(130.5, 97.5, [0]); B = flood(112.5, 144.5, [0, 1, 2, 3])
fig, axs = plt.subplots(1, 4, figsize=(26, 10), dpi=80)
for l in range(4):
    img = np.zeros(w.tm[l].shape + (3,)); img[w.tm[l]] = (0.15, 0.15, 0.15); img[~w.tm[l]] = (0.45, 0.45, 0.45)
    img[A[l]] = (0.2, 0.5, 1.0); img[B[l]] = (0.2, 0.85, 0.3); img[A[l] & B[l]] = (1, 1, 0)
    axs[l].imshow(img, extent=[w.x0, w.x0 + w.nx * 0.1, w.y0 + w.ny * 0.1, w.y0], interpolation='nearest'); axs[l].set_title(LAYERS[l] + '  blue: from fpga ball U20, green: from pmod header, grey: free but cut off, dark: copper', fontsize=8)
fig.savefig(sys.argv[2], bbox_inches='tight')
print('overlap cells', [int((A[l] & B[l]).sum()) for l in range(4)], 'via-free cells in A', int(((A[0] | A[1] | A[2] | A[3]) & ~w.vm).sum()))
