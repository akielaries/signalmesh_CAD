import math, pcbnew
# hand-planned routing with a check on every item: segments and vias are tested against other-net copper
# on their layer (tracks, vias, pads) before they are added, and anything too close is reported
mm = pcbnew.ToMM; FM = pcbnew.FromMM
class RT:
    def __init__(self, path):
        self.b = b = pcbnew.LoadBoard(path); self.bad = []
        self.tr = [[t.GetLayerName(), mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()), t.GetNetname().split('/')[-1]] for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
        self.vi = [[mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)), t.GetNetname().split('/')[-1]] for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        self.pd = []
        for f in b.GetFootprints():
            for p in f.Pads():
                bb = p.GetBoundingBox(); ls = [b.GetLayerName(l) for l in p.GetLayerSet().CuStack()]
                self.pd.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()), p.GetNetname().split('/')[-1], ls, f.GetReference() + '.' + p.GetNumber()))
        self.nets = {str(k).split('/')[-1]: v for k, v in b.GetNetsByName().items()}
    @staticmethod
    def pseg(px, py, ax, ay, bx, by):
        dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
        u = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
        return math.hypot(px - ax - u * dx, py - ay - u * dy)
    def sseg(self, a, b):
        # segment to segment distance, sampled along the first one plus end checks
        n = max(2, int(math.hypot(a[2] - a[0], a[3] - a[1]) / 0.05) + 1); d = 9
        for i in range(n + 1):
            x = a[0] + (a[2] - a[0]) * i / n; y = a[1] + (a[3] - a[1]) * i / n
            d = min(d, self.pseg(x, y, *b))
        return min(d, self.pseg(b[0], b[1], *a), self.pseg(b[2], b[3], *a))
    def prect(self, x0, y0, x1, y1, r):
        cx = min(max(x0, r[0]), r[2]); cy = min(max(y0, r[1]), r[3]); d = math.hypot(x0 - cx, y0 - cy)
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.05) + 1)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n; y = y0 + (y1 - y0) * i / n
            d = min(d, math.hypot(x - min(max(x, r[0]), r[2]), y - min(max(y, r[1]), r[3])))
        return d
    def seg(self, net, ly, w, p0, p1, clr):
        x0, y0, x1, y1 = p0[0], p0[1], p1[0], p1[1]; dx, dy = abs(x1 - x0), abs(y1 - y0)
        if not (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-4): self.bad.append('%s not 0/45/90 %s %s' % (net, p0, p1))
        for t in self.tr:
            if t[0] == ly and t[6] != net and min(t[1], t[3]) - 1 < max(x0, x1) and max(t[1], t[3]) + 1 > min(x0, x1) and min(t[2], t[4]) - 1 < max(y0, y1) and max(t[2], t[4]) + 1 > min(y0, y1):
                d = self.sseg((x0, y0, x1, y1), t[1:5]) - w / 2 - t[5] / 2
                if d < clr - 1e-4: self.bad.append('%s %s seg %s-%s near track %s (%.2f,%.2f) gap %.3f' % (net, ly, p0, p1, t[6], t[1], t[2], d))
        for v in self.vi:
            if v[3] != net and abs(v[0] - (x0 + x1) / 2) < dx / 2 + 1 and abs(v[1] - (y0 + y1) / 2) < dy / 2 + 1:
                d = self.pseg(v[0], v[1], x0, y0, x1, y1) - w / 2
                if d < max(v[2] / 2 + clr, 0.3) - 1e-4: self.bad.append('%s %s seg %s-%s near via %s (%.2f,%.2f) gap %.3f' % (net, ly, p0, p1, v[3], v[0], v[1], d - v[2] / 2))
        for r in self.pd:
            if r[4] != net and ly in r[5] and r[0] - 1 < max(x0, x1) and r[2] + 1 > min(x0, x1) and r[1] - 1 < max(y0, y1) and r[3] + 1 > min(y0, y1):
                d = self.prect(x0, y0, x1, y1, r) - w / 2
                if d < clr - 1e-4: self.bad.append('%s %s seg %s-%s near pad %s gap %.3f' % (net, ly, p0, p1, r[6], d))
        t = pcbnew.PCB_TRACK(self.b); t.SetStart(pcbnew.VECTOR2I(FM(x0), FM(y0))); t.SetEnd(pcbnew.VECTOR2I(FM(x1), FM(y1))); t.SetWidth(FM(w)); t.SetLayer(self.b.GetLayerID(ly)); t.SetNet(self.nets[net]); self.b.Add(t)
        self.tr.append([ly, x0, y0, x1, y1, w, net])
    def path(self, net, ly, w, pts, clr=0.127):
        for a, c in zip(pts, pts[1:]): self.seg(net, ly, w, a, c, clr)
    def via_ok(self, net, x, y, d=0.45, clr=0.127):
        out = []
        for v in self.vi:
            if v[3] != net and math.hypot(v[0] - x, v[1] - y) < (d + v[2]) / 2 + clr: out.append('via %s' % v[3])
        for t in self.tr:
            if t[6] != net and min(t[1], t[3]) - 1 < x < max(t[1], t[3]) + 1 and min(t[2], t[4]) - 1 < y < max(t[2], t[4]) + 1:
                g = self.pseg(x, y, *t[1:5]) - t[5] / 2
                if g < max(d / 2 + clr, 0.3): out.append('track %s %s' % (t[6], t[0]))
        for r in self.pd:
            if r[4] != net and math.hypot(x - min(max(x, r[0]), r[2]), y - min(max(y, r[1]), r[3])) < d / 2 + clr: out.append('pad %s' % r[6])
        return out
    def via(self, net, x, y, d=0.45, h=0.2, clr=0.127):
        o = self.via_ok(net, x, y, d, clr)
        if o: self.bad.append('%s via (%.2f,%.2f): %s' % (net, x, y, ', '.join(sorted(set(o)))))
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y))); v.SetWidth(pcbnew.F_Cu, FM(d)); v.SetDrill(FM(h)); v.SetNet(self.nets[net]); self.b.Add(v)
        self.vi.append([x, y, d, net])
    def find_via(self, net, x, y, r=1.0, d=0.45, step=0.05):
        best = None; n = int(r / step)
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                px, py = x + i * step, y + j * step
                if not self.via_ok(net, px, py, d):
                    q = math.hypot(px - x, py - y)
                    if best is None or q < best[0]: best = (q, round(px, 2), round(py, 2))
        return best
    def save(self, out):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones()); pcbnew.SaveBoard(out, self.b)
