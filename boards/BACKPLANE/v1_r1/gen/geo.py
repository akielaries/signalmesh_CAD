import pcbnew, math, collections
ALL = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'In5.Cu', 'In6.Cu', 'B.Cu']
LID = {'F.Cu': 0, 'In1.Cu': 4, 'In2.Cu': 6, 'In3.Cu': 8, 'In4.Cu': 10, 'In5.Cu': 12, 'In6.Cu': 14, 'B.Cu': 2}


class Geo:
    def __init__(self, path):
        self.b = pcbnew.LoadBoard(path)
        self.obs = collections.defaultdict(list)
        for t in self.b.GetTracks():
            n = t.GetNetname()
            if t.GetClass() == 'PCB_VIA':
                p = t.GetPosition()
                self.addvia(p.x / 1e6, p.y / 1e6, t.GetWidth(pcbnew.F_Cu) / 1e6, n)
            else:
                a, e = t.GetStart(), t.GetEnd()
                self.add(t.GetLayerName(), a.x / 1e6, a.y / 1e6, e.x / 1e6, e.y / 1e6, t.GetWidth() / 1e6, n)
        for f in self.b.GetFootprints():
            for p in f.Pads():
                bb = p.GetBoundingBox(); w, h = bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
                c = bb.GetCenter(); x, y = c.x / 1e6, c.y / 1e6
                # capsule that contains the whole pad rectangle, corners included
                if w >= h: sg = (x - w / 2, y, x + w / 2, y, h)
                else: sg = (x, y - h / 2, x, y + h / 2, w)
                if abs(w - h) < 1e-6: sg = (x, y, x, y, w)
                lys = ALL if p.HasHole() else ['B.Cu' if f.IsFlipped() else 'F.Cu']
                for ly in lys:
                    self.add(ly, *sg, p.GetNetname())

    def add(self, ly, x0, y0, x1, y1, w, n):
        self.obs[ly].append((x0, y0, x1, y1, w / 2, n))

    def addvia(self, x, y, d, n):
        for ly in ALL:
            self.obs[ly].append((x, y, x, y, d / 2, n))

    @staticmethod
    def dss(a, b_):
        # distance between two segments
        def dps(px, py, x0, y0, x1, y1):
            dx, dy = x1 - x0, y1 - y0
            if dx == 0 and dy == 0: return math.hypot(px - x0, py - y0)
            t = max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / (dx * dx + dy * dy)))
            return math.hypot(px - x0 - t * dx, py - y0 - t * dy)
        ax0, ay0, ax1, ay1 = a; bx0, by0, bx1, by1 = b_
        d1 = (ax1 - ax0) * (by0 - ay0) - (ay1 - ay0) * (bx0 - ax0)
        d2 = (ax1 - ax0) * (by1 - ay0) - (ay1 - ay0) * (bx1 - ax0)
        d3 = (bx1 - bx0) * (ay0 - by0) - (by1 - by0) * (ax0 - bx0)
        d4 = (bx1 - bx0) * (ay1 - by0) - (by1 - by0) * (ax1 - bx0)
        if d1 * d2 < 0 and d3 * d4 < 0: return 0.0
        return min(dps(ax0, ay0, *b_), dps(ax1, ay1, *b_), dps(bx0, by0, *a), dps(bx1, by1, *a))

    def clear(self, ly, x0, y0, x1, y1, w, net, clr):
        lo_x, hi_x, lo_y, hi_y = min(x0, x1) - 1, max(x0, x1) + 1, min(y0, y1) - 1, max(y0, y1) + 1
        for o in self.obs[ly]:
            if o[5] == net or max(o[0], o[2]) < lo_x or min(o[0], o[2]) > hi_x or max(o[1], o[3]) < lo_y or min(o[1], o[3]) > hi_y:
                continue
            if self.dss((x0, y0, x1, y1), o[:4]) < o[4] + w / 2 + clr - 1e-6:
                return '%s %s' % (ly[:3], o[5].split('/')[-1])
        return None

    def path_clear(self, ly, pts, w, net, clr):
        for a, c in zip(pts, pts[1:]):
            r = self.clear(ly, a[0], a[1], c[0], c[1], w, net, clr)
            if r: return r
        return None

    def via_clear(self, x, y, d, net, clr):
        for ly in ALL:
            r = self.clear(ly, x, y, x, y, d, net, clr)
            if r: return 'via ' + r
        return None


def items(net, ly, pts, w):
    return [['PCB_TRACK', net, LID[ly], int(round(a[0] * 1e6)), int(round(a[1] * 1e6)), int(round(c[0] * 1e6)), int(round(c[1] * 1e6)), int(round(w * 1e6)), 0] for a, c in zip(pts, pts[1:])]
