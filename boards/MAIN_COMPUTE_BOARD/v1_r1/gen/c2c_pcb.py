import sys, re, pcbnew
# board side of the c2c link: nets, pad nets on U100 lane 2 and J21 rows 14/16, four 0201 coupling caps on the
# back beside J21 (C207-C210), and the ground stub on the lane 2 receive ball removed
src, sch, out = sys.argv[1:4]
b = pcbnew.LoadBoard(src); mm, FM = pcbnew.ToMM, pcbnew.FromMM
def net(n):
    ni = b.FindNet(n)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni)
    return ni
def pad(ref, num, n):
    p = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]; p.SetNet(net(n)); return p
for num, n in (('B6', 'GTP2_TX_P'), ('A6', 'GTP2_TX_N'), ('B10', 'GTP2_RX_P'), ('A10', 'GTP2_RX_N')): pad('U100', num, n)
for num, n in (('a14', 'BP_C2C_TX_P'), ('c14', 'BP_C2C_TX_N'), ('a16', 'BP_C2C_RX_P'), ('c16', 'BP_C2C_RX_N')): pad('J21', num, n)
for t in list(b.GetTracks()):
    # ground links on the two lane 2 receive balls (they were tied to gnd as unused inputs)
    if t.GetNetname() == 'GND' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'F.Cu':
        xs = (mm(t.GetStart().x), mm(t.GetEnd().x)); ys = (mm(t.GetStart().y), mm(t.GetEnd().y))
        if 119.9 < min(xs) and max(xs) < 121.0 and 80.5 < min(ys) and max(ys) < 83.1:
            print('  removed gnd', [round(q, 2) for q in (xs[0], ys[0], xs[1], ys[1])]); b.Remove(t)
for t in list(b.GetTracks()):
    # the two gnd vias that only served those balls
    if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND':
        p = (round(mm(t.GetPosition().x), 2), round(mm(t.GetPosition().y), 2))
        if p in ((119.98, 80.59), (120.92, 80.75)):
            print('  removed gnd via', p); b.Remove(t)
s = open(sch).read()
tpl = b.FindFootprintByReference('C203')
sheet = b.FindFootprintByReference('C203').GetPath().AsString().rsplit('/', 1)[0]
c203 = b.FindFootprintByReference('C203')
# ref, x, y, net on the west pad, net on the east pad
for ref, x, y, wn, en in (('C207', 190.6, 93.2, 'GTP2_TX_P', 'BP_C2C_TX_P'), ('C208', 190.6, 93.9, 'GTP2_TX_N', 'BP_C2C_TX_N'),
                          ('C209', 190.6, 98.2, 'GTP2_RX_P', 'BP_C2C_RX_P'), ('C210', 190.6, 98.9, 'GTP2_RX_N', 'BP_C2C_RX_N')):
    m = re.search(r'\(uuid "([^"]+)"\)\s*\(property "Reference" "%s"' % ref, s, re.S)
    f = pcbnew.FOOTPRINT(tpl); f.ResetUuid()
    for it in list(f.Pads()) + list(f.GraphicalItems()) + list(f.GetFields()) + list(f.Zones()): it.ResetUuid()
    b.Add(f); f.SetReference(ref); f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    if not f.IsFlipped(): f.Flip(f.GetPosition(), False)
    f.SetOrientationDegrees(0)
    f.SetPath(pcbnew.KIID_PATH(sheet + '/' + m.group(1)))
    for k in ('Sheetname', 'Sheetfile'):
        if c203.HasField(k) and f.HasField(k): f.GetField(k).SetText(c203.GetField(k).GetText())
    ps = sorted([p for p in f.Pads() if p.GetNumber()], key=lambda p: p.GetPosition().x)
    # schematic pin 1 is the top label: gtp side on the tx caps, backplane side on the rx caps
    want_w = '1' if ref in ('C207', 'C208') else '2'
    if ps[0].GetNumber() != want_w:
        f.SetOrientationDegrees(180); ps = sorted([p for p in f.Pads() if p.GetNumber()], key=lambda p: p.GetPosition().x)
    ps[0].SetNet(net(wn)); ps[1].SetNet(net(en))
    for p in f.Pads():
        if not p.GetNumber(): p.SetNet(b.FindNet(''))
    f.Reference().SetVisible(False)
    print(' ', ref, f.GetLayerName(), [(p.GetNumber(), p.GetNetname(), round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2)) for p in ps])
pcbnew.SaveBoard(out, b)
