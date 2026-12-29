import sys, math, json, pcbnew
# fmc lane step: move nets to other fpga balls (old fan-outs are dropped) and lift channel runs that get re-landed
# args: board in, board out, fpga_pins.json, moves json (net: [old, new]), lift json (net: layer)
b = pcbnew.LoadBoard(sys.argv[1]); mm, FM = pcbnew.ToMM, pcbnew.FromMM
PINS = json.load(open(sys.argv[3])); UNITS = json.load(open(sys.argv[3].replace('fpga_pins', 'fpga_units')))
MOVE = json.loads(sys.argv[4])  # net: [old, new], or an ordered list of [net, old, new] (needed for swaps)
MOVE = [(k, v[0], v[1]) for k, v in MOVE.items()] if isinstance(MOVE, dict) else [tuple(m) for m in MOVE]  # ordered (net, old, new)
u = b.FindFootprintByReference('U100'); pads = {p.GetNumber(): p for p in u.Pads()}
nets = b.GetNetsByName(); full = {str(k).split('/')[-1]: str(k) for k in nets.keys()}
def netof(name):
    if name not in full:
        ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni); full[name] = name
    return b.GetNetsByName()[full[name]]
def around(c, r=0.8):
    return [t for t in b.GetTracks() if math.hypot(mm(t.GetStart().x - c.x), mm(t.GetStart().y - c.y)) < r and math.hypot(mm(t.GetEnd().x - c.x), mm(t.GetEnd().y - c.y)) < r]
dead = []
for net, old, new in MOVE:
    po, pn = pads[old], pads[new]
    assert po.GetNetname().split('/')[-1] == net, (net, old, po.GetNetname())
    assert pn.GetNetname().startswith('unconnected') or pn.GetNetname() == '', (new, pn.GetNetname())
    was = pn.GetNetname()
    dead += [t for t in around(po.GetPosition()) if t.GetNetname() == po.GetNetname()]
    for t in around(pn.GetPosition()):
        if t.GetNetname() == was: t.SetNet(netof(net))
    pn.SetNet(netof(net)); po.SetNet(netof('unconnected-(U100%s-%s-Pad%s)' % (chr(64 + UNITS[old]), PINS[old], old)))
LIFT = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; a, e = t.GetStart(), t.GetEnd()
    # lift the channel and fpga part of lanes that are re-landed (the stm32 escape stays)
    if n in LIFT and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == LIFT[n] and max(mm(a.x), mm(e.x)) < 149.45 and t not in dead: dead.append(t)
for t in dead:
    a, e = t.GetStart(), t.GetEnd()
    print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), t.GetNetname().split('/')[-1], round(mm(a.x), 2), round(mm(a.y), 2), round(mm(e.x), 2), round(mm(e.y), 2))
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
