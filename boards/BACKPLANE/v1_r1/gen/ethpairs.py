import json, math, sys
# backplane ethernet pairs: explicit centrelines, split into P/N at +-0.2, vias at +-0.3
W, OFF, VOFF, VIA, DR = 0.15, 0.2, 0.3, 0.45, 0.2
F, B = 0, 2
N = lambda v: int(round(v * 1e6))
items = []
def unit(a, b):
    l = math.hypot(b[0] - a[0], b[1] - a[1]); return ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
def offset(pts, s):
    U = [unit(a, b) for a, b in zip(pts, pts[1:])]
    for u in U:
        a = math.degrees(math.atan2(u[1], u[0])) % 45
        assert min(a, 45 - a) < 1e-6, ('off-angle', pts)
    res = []
    for i, p in enumerate(pts):
        if i == 0 or i == len(pts) - 1:
            u = U[0] if i == 0 else U[-1]; res.append((p[0] - s * u[1], p[1] + s * u[0])); continue
        u1, u2 = U[i - 1], U[i]
        a = (p[0] - s * u1[1], p[1] + s * u1[0]); b = (p[0] - s * u2[1], p[1] + s * u2[0])
        den = u1[0] * u2[1] - u1[1] * u2[0]
        t = ((b[0] - a[0]) * u2[1] - (b[1] - a[1]) * u2[0]) / den
        res.append((a[0] + t * u1[0], a[1] + t * u1[1]))
    for i, (a, b) in enumerate(zip(res, res[1:])):
        assert (b[0] - a[0]) * U[i][0] + (b[1] - a[1]) * U[i][1] > 1e-9, ('collapse', pts, i)
    return res
def emit(net, layer, line):
    for a, b in zip(line, line[1:]):
        if (N(a[0]), N(a[1])) != (N(b[0]), N(b[1])):
            items.append(['PCB_TRACK', net, layer, N(a[0]), N(a[1]), N(b[0]), N(b[1]), N(W), 0])
def via(net, p):
    items.append(['PCB_VIA', net, 0, N(p[0]), N(p[1]), N(p[0]), N(p[1]), N(VIA), N(DR)])
def splay_in(line, s, u):
    # last point of an offset line (at +-0.2) -> via centre at +-0.3: 45 degree step over the final 0.3 mm
    e = line[-1]; n = (-u[1], u[0]); k = (VOFF - OFF) * (1 if s > 0 else -1)
    return line[:-1] + [(e[0] - 0.3 * u[0], e[1] - 0.3 * u[1]), (e[0] - 0.2 * u[0] + k * n[0], e[1] - 0.2 * u[1] + k * n[1]), (e[0] + k * n[0], e[1] + k * n[1])]
def splay_out(line, s, u):
    a = line[0]; n = (-u[1], u[0]); k = (VOFF - OFF) * (1 if s > 0 else -1)
    return [(a[0] + k * n[0], a[1] + k * n[1]), (a[0] + 0.2 * u[0] + k * n[0], a[1] + 0.2 * u[1] + k * n[1]), (a[0] + 0.3 * u[0], a[1] + 0.3 * u[1])] + line[1:]
def pair(name, pcap, ncap, fpts, bpts, xk, piny, pright):
    # pcap/ncap: cap pad y. fpts: front centreline from x=89.3 to the via point (last). bpts: back centreline from the
    # via point to the lane heading east (last point x is ignored, the pins set the ends). pright: P on the right of travel
    P, Nn = name + 'P', name + 'N'
    sP = 1 if pright else -1     # offset sign: +s is to the right of travel in y-down coordinates
    c = (pcap + ncap) / 2
    for net, cy, s in ((P, pcap, sP), (Nn, ncap, -sP)):
        fl = offset(fpts, s * OFF)
        uf = unit(fpts[-2], fpts[-1])
        fl = splay_in(fl, s, uf)
        head = [(88.28, cy), (88.745, cy)]
        d = abs(cy - fl[0][1])
        assert abs(d - (fl[0][0] - 88.745)) < 1e-6, (name, 'fan-in is not 45 degrees', d, fl[0])
        emit(net, F, head + fl)
        via(net, fl[-1])
        ub = unit(bpts[0], bpts[1])
        bl = splay_out(offset(bpts, s * OFF), s, ub)
        # pin end: lane heads east; P goes to (xk, piny), N to (xk + 5.08, piny)
        y = bl[-1][1]; px = xk if net == P else xk + 5.08
        dy = abs(piny - y)
        assert bl[-2][0] < px - dy - 0.3, (name, net, 'lane too short')
        bl = bl[:-1] + [(px - dy, y), (px, piny)]
        emit(net, B, bl)
    yp = offset(bpts, sP * OFF)[-1][1]; yn = offset(bpts, -sP * OFF)[-1][1]
    assert abs(piny - yp) < abs(piny - yn), (name, 'P is on the far side of the pin row')
def jog(x, y0, y1):
    return [(x, y0), (x + abs(y1 - y0), y1)]
SL = {0: 100.0, 1: 126.6, 2: 153.2, 3: 179.8, 4: 206.4, 5: 233.0}
T7, T9 = 71.24, 76.32
E = 999.0
# S0 RX: from above into a9/c9
pair('S0_ETH_RX', 67.51, 66.0, [(89.3, 66.755), (89.75, 66.755)], [(89.75, 66.755), (90.5, 66.755), (92.0, 68.255), (92.0, 73.55), (93.5, 75.05), (E, 75.05)], SL[0], T9, True)
# S1: TX hops north on the front over RX
pair('S1_ETH_TX', 83.11, 81.6, [(89.3, 82.355), (91.9, 82.355), (92.5, 81.755), (92.5, 78.4)], [(92.5, 78.4), (92.5, 78.09), (93.0, 77.59)] + jog(108.0, 77.59, 69.97) + [(E, 69.97)], SL[1], T7, True)
pair('S1_ETH_RX', 80.09, 78.58, [(89.3, 79.335), (89.75, 79.335)], [(89.75, 79.335), (90.2, 79.335), (90.995, 80.13)] + jog(109.0, 80.13, 75.05) + [(E, 75.05)], SL[1], T9, True)
# S2
pair('S2_ETH_TX', 84.87, 86.38, [(89.3, 85.625), (89.75, 85.625)], [(89.75, 85.625), (90.2, 85.625), (93.155, 82.67)] + jog(110.0, 82.67, 77.59) + jog(134.0, 77.59, 72.51) + [(E, 72.51)], SL[2], T7, False)
pair('S2_ETH_RX', 87.89, 89.4, [(89.3, 88.645), (89.75, 88.645)], [(89.75, 88.645), (90.2, 88.645), (93.635, 85.21)] + jog(111.0, 85.21, 80.13) + jog(135.0, 80.13, 77.59) + [(E, 77.59)], SL[2], T9, False)
# S3: RX hops south on the front over TX
pair('S3_ETH_TX', 95.69, 94.18, [(89.3, 94.935), (89.75, 94.935)], [(89.75, 94.935), (90.2, 94.935), (90.635, 95.37), (172.94, 95.37), (173.44, 94.87), (173.44, 70.47), (173.94, 69.97), (E, 69.97)], SL[3], T7, True)
pair('S3_ETH_RX', 92.67, 91.16, [(89.3, 91.915), (91.9, 91.915), (92.5, 92.515), (92.5, 97.1)], [(92.5, 97.1), (92.5, 97.41), (93.0, 97.91), (173.74, 97.91), (174.24, 97.41), (174.24, 75.55), (174.74, 75.05), (E, 75.05)], SL[3], T9, True)
# S4
pair('S4_ETH_TX', 97.45, 98.96, [(89.3, 98.205), (89.75, 98.205)], [(89.75, 98.205), (90.2, 98.205), (92.445, 100.45), (199.5, 100.45), (200.0, 99.95), (200.0, 73.01), (200.5, 72.51), (E, 72.51)], SL[4], T7, False)
pair('S4_ETH_RX', 100.47, 101.98, [(89.3, 101.225), (89.75, 101.225)], [(89.75, 101.225), (90.2, 101.225), (91.965, 102.99), (200.3, 102.99), (200.8, 102.49), (200.8, 78.09), (201.3, 77.59), (E, 77.59)], SL[4], T9, False)
# S5: RX hops south on the front over TX
pair('S5_ETH_TX', 108.27, 106.76, [(89.3, 107.515), (89.75, 107.515)], [(89.75, 107.515), (90.2, 107.515), (92.185, 105.53), (226.0, 105.53), (226.5, 105.03), (226.5, 70.47), (227.0, 69.97), (E, 69.97)], SL[5], T7, True)
pair('S5_ETH_RX', 105.25, 103.74, [(89.3, 104.495), (91.9, 104.495), (92.5, 105.095), (92.5, 107.25)], [(92.5, 107.25), (92.5, 107.57), (93.0, 108.07), (226.8, 108.07), (227.3, 107.57), (227.3, 75.55), (227.8, 75.05), (E, 75.05)], SL[5], T9, True)
json.dump(items, open(sys.argv[1], 'w'))
print('items', len(items), 'vias', sum(1 for i in items if i[0] == 'PCB_VIA'))
