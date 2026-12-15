import sys

import pcbnew

# ethernet switch routing on top of the hand-edited board: loads a board, ADDS tracks and vias only and
# saves it under a new name. nothing that is already on the board is moved or removed.
# usage: route_eth.py <board in> <board out>
SRC, DST = sys.argv[1:3]
MM = 1e6
F, B = pcbnew.F_Cu, pcbnew.B_Cu
b = pcbnew.LoadBoard(SRC)
pads = {}
for f_ in b.GetFootprints():
    for p_ in f_.Pads():
        if p_.GetNumber():
            pads.setdefault((f_.GetReference(), p_.GetNumber()), p_)
added = [0, 0]


def at(ref, n):
    p = pads[(ref, str(n))].GetPosition()
    return (p.x / MM, p.y / MM)


def V(x, y):
    return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))


def T(pad, pts, w=0.2, layer=F):
    # track through pts on the net of pad; every segment must be 0 / 45 / 90
    net = pads[(pad[0], str(pad[1]))].GetNet()
    for a, z in zip(pts, pts[1:]):
        dx, dy = abs(z[0] - a[0]), abs(z[1] - a[1])
        if dx < 1e-6 and dy < 1e-6:
            continue
        # pad centres sit a few microns off the grid, so allow that much off-angle
        assert dx < 0.01 or dy < 0.01 or abs(dx - dy) < 0.01, (pad, a, z)
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*a))
        t.SetEnd(V(*z))
        t.SetWidth(int(w * MM))
        t.SetLayer(layer)
        t.SetNet(net)
        b.Add(t)
        added[0] += 1


def via(pad, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y))
    v.SetWidth(F, int(d * MM))
    v.SetDrill(int(drill * MM))
    v.SetNet(pads[(pad[0], str(pad[1]))].GetNet())
    b.Add(v)
    added[1] += 1


U = 'U10'


def local():
    # crystal and load capacitors: xo under the lower can pad to pad 1, xi up the right side to pad 3
    T((U, 32), [at(U, 32), (70.1, 92.95), (68.6, 91.45)])
    T((U, 32), [at('C66', 1), (64.7, 91.4), (65.55, 90.55), (67.7, 90.55), (68.6, 91.45)])
    T((U, 33), [at(U, 33), (69.7, 95.4), (68.6, 94.3), (66.4, 94.3), (66.4, 93.15)])
    T((U, 33), [at('C67', 1), (65.9, 93.2)])
    # band gap resistor, reset rc, mdio pull-up and capacitor
    T((U, 8), [at(U, 8), (77.5, 101.9), (77.82, 102.22), at('R16', 1)])
    T((U, 35), [at(U, 35), (68.0, 98.3), (66.83, 97.13), (66.83, 95.4)])
    T((U, 53), [at(U, 53), (69.7, 105.95), (69.45, 106.2), (67.0, 106.2), (65.4, 107.8), (65.1, 107.8), (65.1, 109.35)])
    # supply pins to their capacitors, shortest way
    T((U, 36), [at(U, 36), (67.3, 98.7), (67.1, 98.5), at('C57', 1)])
    T((U, 39), [at(U, 39), (67.3, 99.9), (67.15, 100.05), at('C50', 1)])
    T((U, 37), [at(U, 37), (67.7, 99.1), (67.7, 99.9)])
    T((U, 45), [at(U, 45), at('C51', 1)])
    T((U, 27), [at(U, 27), (72.1, 96.0)])
    T((U, 21), [at(U, 21), (74.5, 96.0)])
    T((U, 3), [at(U, 3), (77.6, 103.9), (77.95, 104.25), at('C55', 1)])
    T((U, 56), [at(U, 56), (70.9, 107.0)])
    T((U, 61), [at(U, 61), (72.9, 107.0)])
    T((U, 66), [at(U, 66), (74.9, 107.0)])
    T((U, 54), [at(U, 54), (70.1, 106.1), (69.5, 106.7), (69.5, 107.0)])
    # 1.1 V: pin 55 between the two capacitors to the output capacitor and both beads
    T((U, 55), [at(U, 55), (70.5, 106.35), (70.0, 106.85), (70.0, 107.6)])
    T((U, 55), [(70.0, 107.6), (70.0, 115.75)], 0.3)
    # core rail from its bead to the bottom capacitor (between the pads of the output capacitor)
    T((U, 54), [at('FB2', 2), (68.41, 113.0), (69.2, 112.21), (69.2, 110.4), (68.5, 109.7), (68.5, 107.4),
                (68.73, 107.17), at('C58', 1)])
    # led lines: 1-3 leave between the two capacitors and turn up, 4-8 pass below and fan down. the corners of
    # 1-3 are nested so their diagonals keep the same 0.4 mm pitch as the straight runs
    T((U, 42), [at(U, 42), (67.95, 101.1), (67.625, 100.775), (64.2, 100.775), (63.8, 100.375), (63.8, 95.5),
                (63.4, 95.1), at('R19', 2)])
    T((U, 43), [at(U, 43), (67.85, 101.5), (67.525, 101.175), (64.034, 101.175), (63.4, 100.541), (63.4, 97.55),
                (63.0, 97.15), at('R20', 2)])
    T((U, 44), [at(U, 44), (67.75, 101.9), (67.425, 101.575), (63.868, 101.575), (63.0, 100.707), (63.0, 99.6),
                (62.6, 99.2), at('R21', 2)])
    T((U, 46), [at(U, 46), (67.5, 102.7), (67.25, 102.95), (64.27, 102.95), (62.57, 101.25), at('R22', 2)])
    T((U, 47), [at(U, 47), (67.6, 103.1), (67.35, 103.35), (62.17, 103.35)])
    T((U, 48), [at(U, 48), (67.7, 103.5), (67.45, 103.75), (64.6, 103.75), (63.0, 105.35), at('R24', 2)])
    T((U, 49), [at(U, 49), (67.8, 103.9), (67.55, 104.15), (65.25, 104.15), (62.4, 107.0)])
    T((U, 50), [at(U, 50), (67.9, 104.3), (67.65, 104.55), (65.5, 104.55), (63.35, 106.7), (63.35, 109.05),
                (62.95, 109.45), at('R26', 2)])
    for k in range(9):
        T(('D%d' % (4 + k), 1), [at('D%d' % (4 + k), 1), at('R%d' % (19 + k), 1)])
    # led anode rail left of the leds, on to the reset pull-up at the top and the centre tap bead at the bottom
    T(('D4', 2), [(55.9, 95.1), (55.9, 111.5)], 0.4)
    for k in range(9):
        y = at('D%d' % (4 + k), 2)[1]
        T(('D4', 2), [(55.9, y), at('D%d' % (4 + k), 2)], 0.3)
    T(('D4', 2), [(55.9, 95.1), (55.9, 94.6), (56.43, 94.07), (64.9, 94.07), (65.84, 95.01), at('R17', 1)], 0.25)
    T(('D4', 2), [(55.9, 111.5), (55.9, 116.2), (55.1, 117.0), at('FB1', 2)], 0.3)
    # jack centre taps: joined on the back (the pins are through-hole), one via up to the capacitor and bead
    T(('J10', 4), [at('J10', 4), (49.02, 104.48), at('J10', 5), (46.4, 104.48), (46.4, 113.7)], 0.3, B)
    via(('J10', 4), 46.4, 113.7)
    T(('J10', 4), [(46.4, 113.7), (46.4, 114.2), (46.9, 114.7), at('C19', 1)], 0.3)
    T(('J10', 4), [(47.5, 114.7), (47.5, 117.0)], 0.3)


def fan():
    # switch pins to the series capacitors. only the ports whose pins have a legal way out are drawn
    # port 3: three pins on the top row step right past the capacitor, the fourth leaves the right side
    for k, (n, cap, ys) in enumerate(((20, 'C26', 96.75), (19, 'C27', 96.85), (18, 'C28', 96.95))):
        x0, x1 = at(U, n)[0], at(U, n)[0] + 0.25
        yc = at(cap, 1)[1]
        T((U, n), [at(U, n), (x0, ys), (x1, ys - 0.25), (x1, yc + 84.0 - x1), (84.0, yc), at(cap, 1)])
    yc = at('C29', 1)[1]
    T((U, 17), [at(U, 17), (77.05, 98.3), (78.2, 97.15), (78.2, yc + 84.0 - 78.2), (84.0, yc), at('C29', 1)])
    # port 8: down between the two capacitors, right under their vias, up into the bottom four capacitors
    for n, cap, x, yh, xv in ((60, 'C49', 72.45, 109.75, 83.0), (59, 'C48', 72.1, 110.15, 83.4),
                              (58, 'C47', 71.7, 110.55, 83.8), (57, 'C46', 71.35, 110.95, 84.2)):
        px, py = at(U, n)
        cx, cy = at(cap, 1)
        d = x - px
        T((U, n), [(px, py), (px, 106.0 - abs(d)), (x, 106.0), (x, yh - 0.4), (x + 0.4, yh), (xv - 0.4, yh),
                   (xv, yh - 0.4), (xv, cy + cx - xv), (cx, cy)])


def uplink():
    # port 1 to the jack as two pairs: up past the crystal, left above it, down beside the jack. tx pin 1 is
    # reached round the far side of pin 2, rx pin 3 round the far side of pin 6
    for n, yh, xv in ((31, 89.9, 53.8), (30, 89.4, 53.3), (29, 88.6, 52.5), (28, 88.1, 52.0)):
        px, py = at(U, n)
        T((U, n), [(px, py), (px, yh + 0.5)])
        pts = [(px, yh + 0.5), (px - 0.5, yh), (xv + 0.5, yh), (xv, yh + 0.5)]
        if n == 28:
            pts += [(52.0, 100.66), at('J10', 2)]
        elif n == 29:
            pts += [(52.5, 101.43), (52.0, 101.93), (49.53, 101.93), (49.03, 101.43), (49.03, 100.67), at('J10', 1)]
        elif n == 30:
            pts += [(53.3, 105.24), (52.8, 105.74), at('J10', 6)]
        else:
            pts += [(53.8, 106.51), (53.3, 107.01), (49.53, 107.01), (49.03, 106.51), (49.03, 103.21), at('J10', 3)]
        T((U, n), pts, 0.3)


local()
fan()
uplink()
if len(sys.argv) > 3:
    exec(open(sys.argv[3]).read())
b.Save(DST)
print('added %d tracks, %d vias' % tuple(added))
