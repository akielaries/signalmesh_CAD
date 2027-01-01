import json
import sys

import pcbnew

# edits.py <in> <out> <spec.json>: apply a hand edit given in mm
# spec keys: rm [[net, layer, x0, y0, x1, y1]], rmvia [[net, x, y]], setw [[net, layer, x0, y0, x1, y1, width]],
# add [[net, layer, width, [[x, y], ...]]], addvia and setvia [[net, x, y, dia, drill]],
# padnet [[ref, pad, full net name]] (net is created when missing). every rm, rmvia and setw row must match exactly one item or nothing is written
b = pcbnew.LoadBoard(sys.argv[1])
spec = json.load(open(sys.argv[3]))
MM = 1e6
TOL = 3000
sh = lambda n: n.split('/')[-1]
# read everything before any removal
T = []
V = []
nets = {}
for t in b.GetTracks():
    n = sh(t.GetNetname())
    nets[n] = t.GetNet()
    if t.Type() == pcbnew.PCB_VIA_T:
        V.append((n, t.GetPosition().x, t.GetPosition().y, t))
    elif t.GetClass() == 'PCB_TRACK':
        T.append((n, t.GetLayerName(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t))
near = lambda a, c: abs(a - c * MM) <= TOL


def find(r):
    n, ly, x0, y0, x1, y1 = r[:6]
    m = [t for t in T if t[0] == n and t[1] == ly and ((near(t[2], x0) and near(t[3], y0) and near(t[4], x1) and near(t[5], y1)) or
                                                    (near(t[2], x1) and near(t[3], y1) and near(t[4], x0) and near(t[5], y0)))]
    if len(m) != 1:
        sys.exit('EDITS no single match for %r (%d)' % (r, len(m)))
    return m[0][6]


rm = [find(r) for r in spec.get('rm', [])]
sw = [(find(r), r[6]) for r in spec.get('setw', [])]
rv = []
for n, x, y in spec.get('rmvia', []):
    m = [v for v in V if v[0] == n and near(v[1], x) and near(v[2], y)]
    if len(m) != 1:
        sys.exit('EDITS no single via for %r' % ([n, x, y],))
    rv.append(m[0][3])
for n, ly, w, pts in spec.get('add', []):
    if n not in nets:
        sys.exit('EDITS unknown net ' + n)
for ref, num, name in spec.get('padnet', []):
    net = b.FindNet(name)
    if net is None:
        net = pcbnew.NETINFO_ITEM(b, name)
        b.Add(net)
    pads = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num]
    if len(pads) != 1:
        sys.exit('EDITS no single pad %s.%s' % (ref, num))
    pads[0].SetNet(net)
    nets[sh(name)] = net
sv = []
for n, x, y, dia, drill in spec.get('setvia', []):
    m = [v for v in V if v[0] == n and near(v[1], x) and near(v[2], y)]
    if len(m) != 1:
        sys.exit('EDITS no single via for %r' % ([n, x, y],))
    sv.append((m[0][3], dia, drill))
for v, dia, drill in sv:
    v.SetWidth(pcbnew.F_Cu, int(round(dia * MM)))
    v.SetDrill(int(round(drill * MM)))
for n, x, y, dia, drill in spec.get('addvia', []):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, int(round(dia * MM)))
    v.SetDrill(int(round(drill * MM)))
    v.SetNet(nets[n])
    b.Add(v)
for t, w in sw:
    t.SetWidth(int(round(w * MM)))
for n, ly, w, pts in spec.get('add', []):
    for a, z in zip(pts, pts[1:]):
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(pcbnew.VECTOR2I(int(round(a[0] * MM)), int(round(a[1] * MM))))
        s.SetEnd(pcbnew.VECTOR2I(int(round(z[0] * MM)), int(round(z[1] * MM))))
        s.SetWidth(int(round(w * MM)))
        s.SetLayer(b.GetLayerID(ly))
        s.SetNet(nets[n])
        b.Add(s)
for t in rm + rv:
    b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
print('EDITS removed', len(rm), 'tracks', len(rv), 'vias, width set on', len(sw), 'added', sum(len(a[3]) - 1 for a in spec.get('add', [])))
