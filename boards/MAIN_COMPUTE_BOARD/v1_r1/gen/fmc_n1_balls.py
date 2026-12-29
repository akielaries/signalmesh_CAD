import sys, math, json, pcbnew
# fmc north group, step 1: move five nets to free bank 15 balls in lane order, drop the fan-outs left at the old balls,
# lift the old D2/D3 vias and D7's channel run (re-laid one row lower so the via sites beside R21/R22 are open)
b = pcbnew.LoadBoard(sys.argv[1]); mm, FM = pcbnew.ToMM, pcbnew.FromMM
PINS = json.load(open(sys.argv[3])); UNITS = json.load(open(sys.argv[3].replace('fpga_pins', 'fpga_units')))
MOVE = json.loads(sys.argv[4])  # net -> [old ball, new ball]
u = b.FindFootprintByReference('U100'); pads = {p.GetNumber(): p for p in u.Pads()}
nets = b.GetNetsByName(); full = {str(k).split('/')[-1]: str(k) for k in nets.keys()}
def netof(name):
    if name not in full:
        ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni); full[name] = name
    return b.GetNetsByName()[full[name]]
def around(c, r=0.8):
    return [t for t in b.GetTracks() if math.hypot(mm(t.GetStart().x - c.x), mm(t.GetStart().y - c.y)) < r and math.hypot(mm(t.GetEnd().x - c.x), mm(t.GetEnd().y - c.y)) < r]
dead = []
for net, (old, new) in MOVE.items():
    po, pn = pads[old], pads[new]
    assert po.GetNetname().split('/')[-1] == net, (net, old, po.GetNetname())
    assert pn.GetNetname().startswith('unconnected') or pn.GetNetname() == '', (new, pn.GetNetname())
    was = pn.GetNetname()
    dead += [t for t in around(po.GetPosition()) if t.GetNetname() == po.GetNetname()]
    for t in around(pn.GetPosition()):
        if t.GetNetname() == was: t.SetNet(netof(net))
    pn.SetNet(netof(net)); po.SetNet(netof('unconnected-(U100%s-%s-Pad%s)' % (chr(64 + UNITS[old]), PINS[old], old)))
s = b.FindFootprintByReference('U11')
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; a, e = t.GetStart(), t.GetEnd()
    if n in ('FMC_D2', 'FMC_D3') and 160.5 < mm(a.x) < 163 and 100.5 < mm(a.y) < 103 and 160.5 < mm(e.x) < 163: dead.append(t)
    if n == 'FMC_NBL1' and 130.4 < mm(a.x) < 131.1 and 94.4 < mm(a.y) < 95.1 and 130.4 < mm(e.x) < 131.1: dead.append(t)
    if n == 'FMC_D7' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In5.Cu' and max(mm(a.x), mm(e.x)) < 149.45: dead.append(t)
for t in dead:
    a, e = t.GetStart(), t.GetEnd()
    print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), t.GetNetname().split('/')[-1], round(mm(a.x), 2), round(mm(a.y), 2), round(mm(e.x), 2), round(mm(e.y), 2))
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
