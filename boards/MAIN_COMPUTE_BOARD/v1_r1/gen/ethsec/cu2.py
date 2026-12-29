import json, sys
# switch section redo, step 5: ground and 12 V ties that the router does not handle (plane nets)
ids = json.load(open(sys.argv[1])); it = []
N = lambda v: int(round(v * 1e6))
def tr(net, ly, pts, w=0.2):
    for a, c in zip(pts, pts[1:]):
        it.append(['PCB_TRACK', net, ids[ly], N(a[0]), N(a[1]), N(c[0]), N(c[1]), N(w), 0])
def via(net, x, y, d=0.45, h=0.2):
    it.append(['PCB_VIA', net, ids['F.Cu'], N(x), N(y), N(x), N(y), N(d), N(h)])
tr('GND', 'F.Cu', [(178.75, 73.86), (178.75, 74.6), (179.2, 75.05), (179.42, 75.05), (179.75, 75.38)])
tr('GND', 'F.Cu', [(179.75, 75.38), (179.75, 75.71), (180.25, 76.21), (180.75, 76.21)])
tr('GND', 'F.Cu', [(180.75, 76.21), (181.0, 76.15), (181.2, 76.15), (181.75, 75.6), (181.75, 75.38)][1:])
tr('GND', 'F.Cu', [(180.75, 76.21), (180.75, 76.15), (181.2, 76.15)])
via('GND', 183.2, 77.1); tr('GND', 'F.Cu', [(183.2, 77.1), (183.2, 77.85), (182.72, 77.85)])
tr('GND', 'B.Cu', [(174.75, 83.92), (175.08, 84.25), (176.8, 84.25)])
tr('GND', 'B.Cu', [(174.3, 86.82), (174.45, 86.67), (175.1, 86.67)])
tr('GND', 'B.Cu', [(175.9, 88.55), (175.9, 88.0), (175.1, 87.2), (175.1, 86.67)])
json.dump(it, open(sys.argv[2], 'w'))
