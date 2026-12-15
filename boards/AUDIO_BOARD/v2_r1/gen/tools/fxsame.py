import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'MAIN_COMPUTE_BOARD',
                                'v1_r1', 'gen'))
from sx import dump, find, first, parse  # noqa: E402

# compares the fx card (panel y beyond 110.5) of two board files item by item, as text: footprints, tracks,
# vias, zones (outline and fill separately) and drawings. reads the files as text, so it needs no pcbnew
# usage: fxsame.py <board a> <board b>
FX_Y = 110.5


def where(node):
    for key in ('at', 'start', 'center'):
        a = first(node, key)
        if a:
            return float(a[2])
    pts = first(node, 'polygon') or first(node, 'pts')
    if pts:
        xy = first(pts, 'xy') if pts[0] == 'polygon' else first(pts, 'xy')
        if pts[0] == 'polygon':
            xy = first(first(pts, 'pts'), 'xy')
        return float(xy[2])
    return None


def items(path):
    root = parse(open(path).read())
    out = collections.defaultdict(collections.Counter)
    for node in root:
        if not isinstance(node, list) or node[0] not in ('footprint', 'segment', 'arc', 'via', 'zone', 'gr_line',
                                                          'gr_rect', 'gr_circle', 'gr_arc', 'gr_poly', 'gr_text'):
            continue
        y = where(node)
        if y is None or y <= FX_Y:
            continue
        if node[0] == 'zone':
            fill = [c for c in node if isinstance(c, list) and c[0] == 'filled_polygon']
            rest = [c for c in node if not (isinstance(c, list) and c[0] == 'filled_polygon')]
            out['zone'][dump(rest)] += 1
            out['zone fill'][dump(fill)] += 1
        else:
            out[node[0]][dump(node)] += 1
    return out


a, z = items(sys.argv[1]), items(sys.argv[2])
same = True
for kind in sorted(set(a) | set(z)):
    na, nz = sum(a[kind].values()), sum(z[kind].values())
    diff = sum(((a[kind] - z[kind]) + (z[kind] - a[kind])).values())
    print('%-10s %5d / %5d  %s' % (kind, na, nz, 'identical' if not diff else '%d differ' % diff))
    same = same and not diff
print('fx card identical' if same else 'fx card differs')
