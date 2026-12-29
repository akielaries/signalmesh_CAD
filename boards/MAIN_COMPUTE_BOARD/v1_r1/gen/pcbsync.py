import sys

import pcbnew
from sx import find, first, parse

# bring a board in line with a schematic netlist without touching placement or copper: adds missing
# footprints (parked in a row at park x y), swaps footprints whose library id changed (same position),
# updates values, dnp and pad nets. footprints that left the schematic are reported, not removed
# usage: pcbsync.py <board> <netlist.net> <park x> <park y>
PCB, NET, PX, PY = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
FPDIR = '/usr/share/kicad/footprints/'
MM = 1e6
b = pcbnew.LoadBoard(PCB)
root = parse(open(NET).read())
comps = {}
for c in find(first(root, 'components'), 'comp'):
    props = {first(p, 'name')[1]: (first(p, 'value') or [0, ''])[1] for p in find(c, 'property')}
    sp = first(c, 'sheetpath')
    comps[first(c, 'ref')[1]] = dict(ds=(first(c, 'datasheet') or [0, ''])[1], value=first(c, 'value')[1], fp=(first(c, 'footprint') or [0, ''])[1], props=props,
                                     sheet=first(sp, 'names')[1].strip('/'), spath=first(sp, 'tstamps')[1],
                                     ts=first(c, 'tstamps')[1].split()[0])
pinnet = {}
for n in find(first(root, 'nets'), 'net'):
    for x in find(n, 'node'):
        pinnet[(first(x, 'ref')[1], first(x, 'pin')[1])] = first(n, 'name')[1]


def net(name):
    ni = b.FindNet(name)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
    return ni


def make(ref, c):
    lib, name = c['fp'].split(':')
    fp = pcbnew.FootprintLoad(FPDIR + lib + '.pretty', name)
    if fp is None:
        raise SystemExit('cannot load ' + c['fp'])
    fp.SetReference(ref)
    fp.SetFPIDAsString(c['fp'])
    fp.SetPath(pcbnew.KIID_PATH(c['spath'] + c['ts']))
    fp.SetSheetname(c['sheet'])
    fp.SetSheetfile(c['props'].get('Sheetfile', ''))
    if c['ds']:
        fp.SetField('Datasheet', c['ds'])
    return fp


have = {f.GetReference(): f for f in b.GetFootprints()}
k = 0
for ref, c in sorted(comps.items()):
    f = have.get(ref)
    if f is not None and f.GetFPIDAsString() != c['fp']:
        pos, rot, flip = f.GetPosition(), f.GetOrientationDegrees(), f.IsFlipped()
        b.Remove(f)
        f = make(ref, c)
        b.Add(f)
        f.SetPosition(pos)
        if flip:
            f.Flip(pos, False)
        f.SetOrientationDegrees(rot)
        print('swapped', ref, c['fp'])
    elif f is None:
        f = make(ref, c)
        b.Add(f)
        f.SetPosition(pcbnew.VECTOR2I(int((PX + 3 * (k % 12)) * MM), int((PY + 4 * (k // 12)) * MM)))
        k += 1
        print('added', ref, c['fp'])
    if f.GetValue() != c['value']:
        print('value', ref, f.GetValue(), '->', c['value'])
        f.SetValue(c['value'])
    f.SetDNP('dnp' in c['props'])
    if c['ds'] and c['ds'] != '~' and ref == 'TR1':
        f.SetField('Datasheet', c['ds'])
    for p in f.Pads():
        want = pinnet.get((ref, p.GetNumber()))
        if want is None:
            continue
        if p.GetNetname() != want:
            if not (p.GetNetname().startswith('unconnected-') and want.startswith('unconnected-')):
                print('net', ref, p.GetNumber(), p.GetNetname(), '->', want)
            p.SetNet(net(want))
for ref in sorted(set(have) - set(comps)):
    if not ref.startswith(('H', 'FID', 'G', 'REF')):
        print('not in schematic:', ref)
b.Save(PCB)
