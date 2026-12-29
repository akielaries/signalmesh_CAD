import sys, pcbnew
# switch section redo, step 2: new part positions. entry: ref -> (x, y, side, direction of pad 1 from the centre)
src, dst = sys.argv[1:3]
b = pcbnew.LoadBoard(src)
PL = {
    'TR1': (183.5, 85.5, 'B', None), 'C320': (189.85, 82.3, 'B', None), 'C321': (189.85, 88.65, 'B', None), 'R53': (187.9, 77.9, 'B', 'W'),
    'R162': (176.49, 75.2, 'B', 'E'), 'R164': (178.74, 75.2, 'B', 'E'), 'R163': (178.01, 76.9, 'B', 'W'), 'R165': (180.26, 76.9, 'B', 'W'),
    'C314': (179.75, 74.9, 'F', 'N'), 'R50': (180.75, 75.7, 'F', 'N'), 'C110': (181.75, 74.9, 'F', 'N'),
    'R56': (181.24, 75.55, 'B', 'E'), 'R57': (182.76, 74.55, 'B', 'W'), 'R58': (184.6, 75.23, 'B', 'N'), 'R59': (186.51, 74.0, 'B', 'W'),
    'R35': (184.9, 76.6, 'F', 'W'),
    'C118': (176.45, 79.5, 'B', None), 'FB9': (176.05, 82.45, 'B', 'N'),
    'C318': (174.75, 84.4, 'B', None), 'C109': (175.9, 89.5, 'B', None),
    'C319': (174.3, 87.3, 'B', None), 'R161': (174.3, 89.6, 'B', None),
}
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * 1e6)), int(round(y * 1e6)))
for r, (x, y, side, d) in PL.items():
    f = b.FindFootprintByReference(r)
    if (side == 'F') == f.IsFlipped():
        f.SetLayerAndFlip(pcbnew.F_Cu if side == 'F' else pcbnew.B_Cu)
    f.SetPosition(V(x, y))
    if d:
        want = {'E': (1, 0), 'W': (-1, 0), 'N': (0, -1), 'S': (0, 1)}[d]
        for a in (0, 90, 180, 270):
            f.SetOrientationDegrees(a)
            p = [q for q in f.Pads() if q.GetNumber() == '1'][0].GetPosition()
            dx, dy = p.x / 1e6 - x, p.y / 1e6 - y
            if dx * want[0] + dy * want[1] > 0.3:
                break
        else:
            raise SystemExit('no orientation for ' + r)
    print(r, [(q.GetNumber(), round(q.GetPosition().x / 1e6, 2), round(q.GetPosition().y / 1e6, 2)) for q in f.Pads()][:3])
b.Save(dst)
