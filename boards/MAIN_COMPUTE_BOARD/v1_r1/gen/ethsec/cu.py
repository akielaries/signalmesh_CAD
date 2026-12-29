import json, sys
# switch section redo, step 3: hand-planned copper. layers: 0 F, 2 B, In2 4, In5 10 (addonly layer ids are read from the dump)
ids = json.load(open(sys.argv[1]))
it = []
N = lambda v: int(round(v * 1e6))
def tr(net, ly, pts, w=0.1):
    for a, c in zip(pts, pts[1:]):
        it.append(['PCB_TRACK', net, ids[ly], N(a[0]), N(a[1]), N(c[0]), N(c[1]), N(w), 0])
def via(net, x, y, d=0.45, h=0.2):
    it.append(['PCB_VIA', net, ids['F.Cu'], N(x), N(y), N(x), N(y), N(d), N(h)])
M = '/MCU_IO/'
# port 2 tx: straight down the west side of the transformer pads
tr(M + 'ETH2_TXP', 'B.Cu', [(177.75, 72.66), (177.75, 73.55), (177.0, 74.3), (177.0, 83.29), (177.3, 83.59), (179.01, 83.59)])
tr(M + 'ETH2_TXN', 'B.Cu', [(178.25, 72.66), (178.25, 73.55), (177.5, 74.3), (177.5, 80.76), (177.8, 81.06), (179.01, 81.06)])
# port 2 rx: under the transformer body, rxp crosses to the west side between the two unused pads
tr(M + 'ETH2_RXP', 'B.Cu', [(179.25, 72.66), (179.25, 78.6), (180.0, 79.35), (180.0, 85.2), (179.7, 85.5), (177.9, 85.5), (177.6, 85.8), (177.6, 89.64), (177.9, 89.94), (179.01, 89.94)])
tr(M + 'ETH2_RXN', 'B.Cu', [(179.75, 72.66), (179.75, 78.704), (180.28, 79.234), (180.28, 87.0), (179.87, 87.41), (179.01, 87.41)])
# termination commons between the pairs
tr('ETH_AVDD', 'B.Cu', [(178.23, 75.2), (178.38, 75.35), (178.38, 76.75), (178.52, 76.9)], 0.2)
via('ETH_AVDD', 178.38, 76.05)
# centre taps
tr(M + 'ETH2_CT_TX', 'B.Cu', [(179.01, 82.33), (177.7, 82.33)], 0.2); via(M + 'ETH2_CT_TX', 177.7, 82.4)
tr(M + 'ETH2_CT_RX', 'B.Cu', [(179.01, 88.67), (180.6, 88.67)], 0.2); via(M + 'ETH2_CT_RX', 180.6, 88.67)
# pins 5 6 7: vias to the parts on the front
tr(M + 'ETH_A1V8', 'B.Cu', [(180.25, 72.66), (180.25, 73.95)], 0.15); via(M + 'ETH_A1V8', 180.25, 73.95)
tr(M + 'ETH_A1V8', 'F.Cu', [(180.25, 73.95), (179.78, 74.42), (179.75, 74.42)], 0.2)
tr(M + 'ETH_ISET', 'B.Cu', [(180.75, 72.66), (180.75, 74.6)], 0.15); via(M + 'ETH_ISET', 180.75, 74.6)
tr(M + 'ETH_ISET', 'F.Cu', [(180.75, 74.6), (180.75, 75.19)], 0.2)
tr('ETH_AVDD', 'B.Cu', [(181.25, 72.66), (181.25, 73.95)], 0.15); via('ETH_AVDD', 181.25, 73.95)
tr('ETH_AVDD', 'F.Cu', [(181.25, 73.95), (181.72, 74.42), (181.75, 74.42)], 0.2)
tr('ETH_AVDD', 'B.Cu', [(180.75, 75.55), (180.75, 76.9), (181.25, 76.9)], 0.2); via('ETH_AVDD', 181.25, 76.9)
# port 1 tx: down to a via pair, then east on in2 to the existing pair
tr(M + 'ETH_TXP', 'B.Cu', [(181.75, 72.66), (181.75, 76.3)]); via(M + 'ETH_TXP', 181.75, 76.3)
tr(M + 'ETH_TXN', 'B.Cu', [(182.25, 72.66), (182.25, 77.05)]); via(M + 'ETH_TXN', 182.25, 77.05)
tr(M + 'ETH_TXP', 'In2.Cu', [(181.75, 76.3), (187.92, 76.3), (189.95, 74.27)])
tr(M + 'ETH_TXN', 'In2.Cu', [(182.25, 77.05), (182.72, 76.58), (188.0, 76.58), (190.05, 74.53)])
# port 1 rx: in5 pair continues south-east to a via pair beside the pin row
tr(M + 'ETH_RXP', 'In5.Cu', [(184.27, 72.05), (184.6, 72.38), (184.6, 74.0)]); via(M + 'ETH_RXP', 184.6, 74.0)
tr(M + 'ETH_RXN', 'In5.Cu', [(184.53, 71.95), (185.2, 72.62), (185.2, 74.0)]); via(M + 'ETH_RXN', 185.2, 74.0)
tr(M + 'ETH_RXP', 'B.Cu', [(182.75, 72.66), (182.75, 73.75), (183.0, 74.0), (184.6, 74.0), (184.6, 74.72)])
tr(M + 'ETH_RXN', 'B.Cu', [(183.25, 72.66), (183.25, 73.2), (184.9, 73.2), (185.2, 73.5), (185.2, 74.0), (186.0, 74.0)])
# magnetics to the backplane connector: one lane per line between the connector pin rows
tr('BP_ETH_TXN', 'B.Cu', [(187.99, 81.06), (188.9, 81.06), (191.0, 78.96), (191.0, 76.6), (191.71, 75.89), (192.62, 75.89)])
tr('BP_ETH_TXP', 'B.Cu', [(187.99, 83.59), (190.3, 83.59), (191.4, 82.49), (191.4, 77.6), (191.84, 77.16), (196.43, 77.16), (197.7, 75.89)])
tr('BP_ETH_RXN', 'B.Cu', [(187.99, 87.41), (188.9, 87.41), (191.53, 84.78), (193.5, 84.78), (193.89, 84.39), (193.89, 81.36), (193.5, 80.97), (192.62, 80.97)])
tr('BP_ETH_RXP', 'B.Cu', [(187.99, 89.94), (188.7, 89.94), (188.78, 89.86), (196.0, 89.86), (196.43, 89.43), (196.43, 82.24), (197.7, 80.97)])
tr(M + 'BP_ETH_CT_TX', 'B.Cu', [(187.99, 82.33), (189.4, 82.33), (189.85, 82.78)], 0.2)
tr(M + 'BP_ETH_CT_RX', 'B.Cu', [(187.99, 88.67), (189.39, 88.67), (189.85, 89.13)], 0.2)
tr('GND', 'B.Cu', [(189.85, 81.82), (189.1, 81.82)], 0.2); via('GND', 189.1, 81.82)
tr('GND', 'B.Cu', [(189.85, 88.17), (189.1, 88.17)], 0.2); via('GND', 189.1, 88.17)
# reset pull-up moved beside the reset line
tr('ETH_NRST', 'B.Cu', [(186.55, 78.35), (186.94, 78.35), (187.39, 77.9)], 0.127)
tr('+3V3', 'B.Cu', [(188.41, 77.9), (189.1, 77.9)], 0.2); via('+3V3', 189.1, 77.9)
json.dump(it, open(sys.argv[2], 'w')); print('items', len(it))
