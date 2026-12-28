import math
import sys
import pcbnew
# move the pmod socket J25 and the softcore swd header J14 to the top side, with the local copper changes
# that makes room: FB3 to the bottom, +5V_FFC under the socket on B.Cu, SC_UART_TX through the gap between
# the pad rows, the I2C1_SDA via shifted out of a pad. the pmod and swd signal nets are left open for the router
# usage: conntop.py <board>
PCB = sys.argv[1]
MM = 1e6
b = pcbnew.LoadBoard(PCB)
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
L = {n: b.GetLayerID(n) for n in ('F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu')}
mm = pcbnew.ToMM


def near(p, x, y, tol=0.03):
    return abs(mm(p.x) - x) < tol and abs(mm(p.y) - y) < tol


def find(net, layer, a, z):
    for t in b.Tracks():
        if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == net and t.GetLayer() == L[layer]:
            if (near(t.GetStart(), *a) and near(t.GetEnd(), *z)) or (near(t.GetStart(), *z) and near(t.GetEnd(), *a)):
                return t
    raise SystemExit('track not found %s %s %s %s' % (net, layer, a, z))


def via_at(net, x, y):
    for t in b.Tracks():
        if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net and near(t.GetPosition(), x, y):
            return t
    raise SystemExit('via not found %s %s %s' % (net, x, y))


def track(net, layer, pts, w):
    for a, z in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*a)); t.SetEnd(V(*z)); t.SetWidth(int(w * MM)); t.SetLayer(L[layer]); t.SetNet(b.FindNet(net))
        b.Add(t)


def via(net, x, y, d=0.45, h=0.2):
    t = pcbnew.PCB_VIA(b)
    t.SetPosition(V(x, y)); t.SetWidth(pcbnew.F_Cu, int(d * MM)); t.SetDrill(int(h * MM)); t.SetNet(b.FindNet(net))
    t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    b.Add(t)


# geometry is read before anything is removed
kill = [t for t in b.Tracks() if t.GetNetname() in ['PMOD_IO%d' % i for i in range(8)]]
kill.append(find('+5V_FFC', 'F.Cu', (145.6, 59.4), (172.0, 59.4)))
kill += [find('SC_UART_TX', 'F.Cu', (143.275, 63.875), (147.225, 59.925)), find('SC_UART_TX', 'F.Cu', (147.225, 59.925), (150.425, 59.925))]
# old power stubs on the bottom: pad to fanout via. the socket's vias go too, the header's are reused
for ref, nums, with_via in (('J25', ('9', '10', '11', '12'), True), ('J14', ('1', '3', '5', '9'), False)):
    for p in b.FindFootprintByReference(ref).Pads():
        if p.GetNumber() not in nums:
            continue
        c = p.GetPosition()
        for t in b.Tracks():
            if t.GetClass() != 'PCB_TRACK' or t.GetLayer() != L['B.Cu'] or t.GetNetname() != p.GetNetname():
                continue
            for a, z in ((t.GetStart(), t.GetEnd()), (t.GetEnd(), t.GetStart())):
                if near(a, mm(c.x), mm(c.y), 0.05):
                    kill.append(t)
                    if with_via:
                        others = [u for u in b.Tracks() if u.GetClass() == 'PCB_TRACK' and u.GetNetname() == t.GetNetname() and u.m_Uuid != t.m_Uuid
                                  and (near(u.GetStart(), mm(z.x), mm(z.y), 0.05) or near(u.GetEnd(), mm(z.x), mm(z.y), 0.05))]
                        if not others:
                            kill += [u for u in b.Tracks() if u.GetClass() == 'PCB_VIA' and u.GetNetname() == t.GetNetname() and near(u.GetPosition(), mm(z.x), mm(z.y), 0.05)]
diag5 = find('+5V_FFC', 'F.Cu', (135.8, 69.2), (145.6, 59.4))
kill += [via_at('I2C1_SDA', 149.057, 65.703), find('I2C1_SDA', 'B.Cu', (149.057, 65.703), (151.957, 68.603))]
tob = [t for t in b.Tracks() if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == L['F.Cu'] and t.GetNetname() in ('+3V3', '+3V3_VDDA')
       and all(146.5 < mm(p.x) < 149.0 and 60.5 < mm(p.y) < 62.0 for p in (t.GetStart(), t.GetEnd()))]
for t in tob:
    t.SetLayer(L['B.Cu'])
print('fb3 tracks to bottom', len(tob), 'removed', len(kill))
for t in kill:
    b.Remove(t)

for ref, x, y, rot in (('J25', 153.05, 62.75, 270), ('J14', 132.0, 64.75, 90)):
    f = b.FindFootprintByReference(ref)
    f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    f.SetPosition(V(x, y))
f = b.FindFootprintByReference('FB3')
p0 = f.GetPosition()
f.Flip(p0, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
f.SetOrientationDegrees(f.GetOrientationDegrees() + 180)
f.SetPosition(pcbnew.VECTOR2I(p0.x - int(0.25 * MM), p0.y))   # clear of the socket's ground via
for r in ('J25', 'J14', 'FB3'):
    f = b.FindFootprintByReference(r)
    print(r, b.GetLayerName(f.GetLayer()), [(p.GetNumber(), p.GetNetname(), round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2)) for p in f.Pads()])

# +5V_FFC passes under the socket on the bottom
if near(diag5.GetEnd(), 145.6, 59.4):
    diag5.SetEnd(V(145.3, 59.7))
else:
    diag5.SetStart(V(145.3, 59.7))
via('+5V_FFC', 145.3, 59.7, 0.6, 0.3)
via('+5V_FFC', 160.9, 59.4, 0.6, 0.3)
track('+5V_FFC', 'B.Cu', [(145.3, 59.7), (145.6, 59.4), (160.9, 59.4)], 0.3)
track('+5V_FFC', 'F.Cu', [(160.9, 59.4), (172.0, 59.4)], 0.3)
# softcore uart tx runs between the two pad rows
track('SC_UART_TX', 'F.Cu', [(143.275, 63.875), (144.4, 62.75), (150.425, 62.75), (150.425, 59.925)], 0.127)
# i2c via out of the socket's ground pad
track('I2C1_SDA', 'In5.Cu', [(149.057, 65.703), (150.56, 65.703)], 0.127)
via('I2C1_SDA', 150.56, 65.703)
track('I2C1_SDA', 'B.Cu', [(150.56, 65.703), (150.56, 67.206), (151.957, 68.603)], 0.127)
# socket power
# socket power: vias in the pads to the planes, placed clear of the inner-layer tracks under them
track('+3V3', 'F.Cu', [(146.7, 60.23), (146.7, 61.54), (146.96, 61.8)], 0.3)
via('+3V3', 146.7, 66.3)
via('GND', 149.24, 61.16)
via('GND', 149.24, 66.4)
# swd header power: the old fanout vias sit beside the new pads
track('+3V3', 'F.Cu', [(128.79, 65.88), (129.46, 66.55), (129.46, 66.7)], 0.25)
track('GND', 'F.Cu', [(130.73, 65.05), (130.73, 66.7)], 0.25)
track('GND', 'F.Cu', [(132.0, 65.05), (132.0, 66.7)], 0.25)
track('GND', 'F.Cu', [(135.21, 65.88), (134.54, 66.55), (134.54, 66.7)], 0.25)
b.Save(PCB)
