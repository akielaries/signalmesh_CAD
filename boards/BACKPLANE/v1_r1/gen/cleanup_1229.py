import gc, json, os, re, sys, uuid, pcbnew
gc.disable(); gone = []
# backplane cleanup: pwr_flag markers on the undriven power pins (schematic), idle fuse-pad vias removed,
# silk labels moved clear of parts, mounting hole references hidden
erc = json.load(open(sys.argv[1])); sheets = {}
n = 0
for s in erc['sheets']:
    for v in s['violations']:
        if v['type'] != 'power_pin_not_driven': continue
        f = s['path'].strip('/') + '.kicad_sch'; p = v['items'][0]['pos']
        t = sheets.setdefault(f, open(f).read())
        assert '(symbol "power:PWR_FLAG"' in t
        m = re.search(r'\n\t\(symbol\n\t\t\(lib_id "power:GND"\)', t); a = m.start(); d = 0; k = a + 1
        while True:
            if t[k] == '(': d += 1
            elif t[k] == ')':
                d -= 1
                if d == 0: break
            k += 1
        blk = t[a:k + 1]
        old_at = re.search(r'\(at ([\d.]+) ([\d.]+) \d+\)', blk).group(0); ref = re.search(r'\(reference "([^"]+)"\)', blk).group(1)
        n += 1; x, y = p['x'] * 100 if p['x'] < 5 else p['x'], p['y'] * 100 if p['y'] < 5 else p['y']
        nb = blk.replace('power:GND', 'power:PWR_FLAG').replace('"Value" "GND"', '"Value" "PWR_FLAG"').replace(ref, '#FLG%02d' % n)
        nb = re.sub(r'\(at [\d.]+ [\d.]+ (\d+)\)', lambda q: '(at %s %s %s)' % (('%.2f' % x).rstrip('0').rstrip('.'), ('%.2f' % y).rstrip('0').rstrip('.'), q.group(1)), nb)
        nb = re.sub(r'\(uuid "[^"]+"\)', lambda q: '(uuid "%s")' % uuid.uuid4(), nb)
        sheets[f] = t[:k + 1] + nb + t[k + 1:]
for f, t in sheets.items(): open(f, 'w').write(t)
print('pwr flags added', n)
b = pcbnew.LoadBoard('BACKPLANE.kicad_pcb'); mm, FM = pcbnew.ToMM, pcbnew.FromMM
rm = 0
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_VIA_T and 52 < mm(t.GetPosition().x) < 57 and 37 < mm(t.GetPosition().y) < 43 and t.GetNetname().split('/')[-1] in ('VBUS', 'VIN_RAW'):
        b.Remove(t); gone.append(t); rm += 1
print('idle vias removed', rm)
# obstacles for silk: front pads, other silk text, footprint silk outlines (approximated by courtyard boxes)
obs = []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(pcbnew.F_Cu):
            bb = p.GetBoundingBox(); obs.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
    if not f.IsFlipped():
        cy = f.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            bb = cy.BBox(); obs.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
for f in b.GetFootprints():
    for fld in (f.Reference(), f.Value()):
        if fld.IsVisible() and fld.GetLayer() == pcbnew.F_SilkS and f.GetReference() != 'U1':
            bb = fld.GetBoundingBox(); obs.append((mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
texts = [g for g in b.GetDrawings() if g.GetClass() == 'PCB_TEXT' and g.GetLayer() == pcbnew.F_SilkS]
def tb(g):
    bb = g.GetBoundingBox(); return (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
def free(box, skip):
    for o in obs + [tb(g) for g in texts if g is not skip]:
        if box[0] < o[2] + 0.25 and box[2] > o[0] - 0.25 and box[1] < o[3] + 0.25 and box[3] > o[1] - 0.25: return False
    return True
def relocate(g, label):
    x0, y0, x1, y1 = tb(g); best = None
    for dy in [k * 0.2 for k in range(-40, 41)]:
        for dx in [k * 0.2 for k in range(-40, 41)]:
            if free((x0 + dx, y0 + dy, x1 + dx, y1 + dy), g):
                c = abs(dx) + abs(dy) * 1.2
                if best is None or c < best[0]: best = (c, dx, dy)
    if best:
        g.SetPosition(pcbnew.VECTOR2I(g.GetPosition().x + FM(best[1]), g.GetPosition().y + FM(best[2]))); print('  moved %s by (%.1f, %.1f)' % (label, best[1], best[2]))
    else: print('  no free spot for', label)
for g in texts:
    if g.GetText() in ('RS485 TERM', 'CAN TERM') and mm(g.GetPosition().x) < 120: relocate(g, g.GetText())
u1 = b.FindFootprintByReference('U1').Reference()
class W:  # same interface for a footprint field
    pass
x0, y0, x1, y1 = tb(u1); best = None
for dy in [k * 0.2 for k in range(-30, 31)]:
    for dx in [k * 0.2 for k in range(-30, 31)]:
        box = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
        ok = all(not (box[0] < o[2] + 0.25 and box[2] > o[0] - 0.25 and box[1] < o[3] + 0.25 and box[3] > o[1] - 0.25) for o in obs + [tb(g) for g in texts])
        if ok and (best is None or abs(dx) + abs(dy) < best[0]): best = (abs(dx) + abs(dy), dx, dy)
if best: u1.SetPosition(pcbnew.VECTOR2I(u1.GetPosition().x + FM(best[1]), u1.GetPosition().y + FM(best[2]))); print('  moved U1 reference by (%.1f, %.1f)' % (best[1], best[2]))
for r in ('H1', 'H2'): b.FindFootprintByReference(r).Reference().SetVisible(False)
b.Save('BACKPLANE.kicad_pcb')
sys.stdout.flush(); os._exit(0)
