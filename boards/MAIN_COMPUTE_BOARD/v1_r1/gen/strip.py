import pcbnew, sys, collections, json
# strip.py <in> <out> [list.json]: remove routed copper of digital signal nets that touch the STM32 or the FPGA
# kept: power, DDR, coupled pairs, USB, DAC classes and local nets that touch neither package
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
KEEPCLS = ('PWR', 'DDR', 'DIFF100', 'USB90', 'DAC')
KEEPNET = ('HSE_IN', 'HSE_OUT', 'LSE_IN', 'LSE_OUT', 'VCAP', 'DDR_ZQ', 'VREF_DDR', 'GTP_RREF', 'ULPI_XI', 'ULPI_XO')
big = set()
for r in ('U11', 'U100'):
    for p in b.FindFootprintByReference(r).Pads(): big.add(p.GetNetname())
strip = set()
for n, ni in b.GetNetsByName().items():
    n = str(n)
    if n not in big or not n or n.startswith('unconnected'): continue
    cls = ni.GetNetClassName()
    if any(k in cls.split(',') for k in KEEPCLS) or n.split('/')[-1] in KEEPNET: continue
    strip.add(n)
dead = [t for t in b.GetTracks() if t.GetNetname() in strip]
c = collections.Counter('via' if t.Type() == pcbnew.PCB_VIA_T else 'seg' for t in dead)
tot = collections.Counter('via' if t.Type() == pcbnew.PCB_VIA_T else 'seg' for t in b.GetTracks())
print('nets stripped', len(strip), 'removed', dict(c), 'of', dict(tot))
if len(sys.argv) > 3: json.dump(sorted(strip), open(sys.argv[3], 'w'), indent=0)
for t in dead: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[2], b)
