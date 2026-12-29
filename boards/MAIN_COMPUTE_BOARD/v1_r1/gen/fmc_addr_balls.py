import sys, math, pcbnew
# fmc address step: permute fpga bank 15 address balls to the lane order (pads plus their fan-out stubs and vias)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
NEW = {'G20': 'FMC_A6', 'H20': 'FMC_A7', 'H18': 'FMC_A8', 'G18': 'FMC_A18', 'H17': 'FMC_A17', 'J16': 'FMC_A16', 'J22': 'FMC_A10', 'K22': 'FMC_A11',
       'G16': 'FMC_A0', 'G15': 'FMC_A5', 'H15': 'FMC_A1', 'G13': 'FMC_A4'}
u = b.FindFootprintByReference('U100'); pads = {p.GetNumber(): p for p in u.Pads()}
old = {k: pads[k].GetNetname() for k in NEW}
full = {n.split('/')[-1]: n for n in old.values()}
assert sorted(full) == sorted(NEW.values()), (sorted(full), sorted(NEW.values()))
nets = b.GetNetsByName()
todo = []
for k, n in NEW.items():
    p = pads[k]; c = p.GetPosition()
    for t in b.GetTracks():
        if t.GetNetname() == old[k] and math.hypot(mm(t.GetStart().x - c.x), mm(t.GetStart().y - c.y)) < 0.8 and math.hypot(mm(t.GetEnd().x - c.x), mm(t.GetEnd().y - c.y)) < 0.8: todo.append((t, full[n]))
    todo.append((p, full[n]))
for it, n in todo: it.SetNet(nets[n])
print('renamed items', len(todo)); print({k: (old[k].split('/')[-1], NEW[k]) for k in NEW})
# a9 fan-out via is left alone here; d0 d1 a9 come later
pcbnew.SaveBoard(sys.argv[2], b)
