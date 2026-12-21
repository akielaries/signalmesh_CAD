import math
import sys

import pcbnew

# global fiducials for assembly: three per side that carries parts, near three corners, each on a spot with
# no copper of any kind within 1.5 mm on that side and no silkscreen over its mask opening. board-only
# footprints (not in the schematic, not in the bom). usage: fiducials.py <board>
PCB = sys.argv[1]
MM = 1e6
KEEP = 1.6
b = pcbnew.LoadBoard(PCB)
e = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = e.GetLeft() / MM, e.GetTop() / MM, e.GetRight() / MM, e.GetBottom() / MM
sides = {pcbnew.F_Cu: any(not f.IsFlipped() for f in b.GetFootprints()), pcbnew.B_Cu: any(f.IsFlipped() for f in b.GetFootprints())}
obs = {pcbnew.F_Cu: [], pcbnew.B_Cu: []}
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        for ly in obs:
            obs[ly].append((p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2))
    elif t.GetLayer() in obs:
        s, en = t.GetStart(), t.GetEnd()
        obs[t.GetLayer()].append((s.x / MM, s.y / MM, en.x / MM, en.y / MM, t.GetWidth() / MM / 2))
for f in b.GetFootprints():
    r = f.GetBoundingBox(True)
    lys = [pcbnew.B_Cu] if f.IsFlipped() else [pcbnew.F_Cu]
    if any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in f.Pads()):
        lys = [pcbnew.F_Cu, pcbnew.B_Cu]
    for ly in lys:
        obs[ly].append(('box', r.GetLeft() / MM, r.GetTop() / MM, r.GetRight() / MM, r.GetBottom() / MM))
for d in b.GetDrawings():
    if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        r = d.GetBoundingBox()
        obs[pcbnew.F_Cu if d.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Cu].append(('box', r.GetLeft() / MM, r.GetTop() / MM, r.GetRight() / MM, r.GetBottom() / MM))


KO = []
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and (z.GetDoNotAllowPads() or z.GetDoNotAllowFootprints()):
        bb = z.GetBoundingBox()
        KO.append((z, bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))


def in_keepout(x, y):
    for z, a, c, d, e_ in KO:
        if a - 1.2 < x < d + 1.2 and c - 1.2 < y < e_ + 1.2:
            for dx, dy in ((0, 0), (1.1, 0), (-1.1, 0), (0, 1.1), (0, -1.1)):
                if z.Outline().Contains(pcbnew.VECTOR2I(int((x + dx) * MM), int((y + dy) * MM))):
                    return True
    return False


def clear(ly, x, y):
    if in_keepout(x, y):
        return False
    for o in obs[ly]:
        if o[0] == 'box':
            if o[1] - KEEP < x < o[3] + KEEP and o[2] - KEEP < y < o[4] + KEEP:
                return False
            continue
        x0, y0, x1, y1, w = o
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / L2))
        if math.hypot(x - x0 - t * dx, y - y0 - t * dy) - w < KEEP:
            return False
    return True


added = []
n = 1
corners = [(X0, Y0, 1, 1), (X1, Y0, -1, 1), (X0, Y1, 1, -1), (X1, Y1, -1, -1)]
for ly, used in sides.items():
    if not used:
        continue
    got = 0
    for cx, cy, sx, sy in corners:
        if got == 3:
            break
        spot = None
        for r in [k * 0.5 for k in range(6, 90)]:
            for k in range(0, int(r * 2) + 1):
                for x, y in ((cx + sx * (3.0 + k * 0.5), cy + sy * (3.0 + r - k * 0.5)),):
                    if X0 + 3 <= x <= X1 - 3 and Y0 + 3 <= y <= Y1 - 3 and clear(ly, x, y):
                        spot = (x, y)
                        break
                if spot:
                    break
            if spot:
                break
        if not spot:
            continue
        f = pcbnew.FootprintLoad('/usr/share/kicad/footprints/Fiducial.pretty', 'Fiducial_1mm_Mask2mm')
        f.SetFPID(pcbnew.LIB_ID('Fiducial', 'Fiducial_1mm_Mask2mm'))
        f.SetReference('FID%d' % n)
        f.SetValue('Fiducial')
        f.SetPosition(pcbnew.VECTOR2I(int(spot[0] * MM), int(spot[1] * MM)))
        b.Add(f)
        if ly == pcbnew.B_Cu:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM if hasattr(pcbnew, 'FLIP_DIRECTION_TOP_BOTTOM') else False)
        f.SetBoardOnly(True)
        f.SetExcludedFromBOM(True)
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        obs[ly].append(('box', spot[0] - 1, spot[1] - 1, spot[0] + 1, spot[1] + 1))
        added.append(('FID%d' % n, 'top' if ly == pcbnew.F_Cu else 'bottom', round(spot[0], 1), round(spot[1], 1)))
        n += 1
        got += 1
b.Save(PCB)
print('fiducials:', added)
