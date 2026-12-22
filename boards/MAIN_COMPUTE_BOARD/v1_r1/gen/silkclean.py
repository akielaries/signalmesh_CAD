import json
import re
import sys

import pcbnew

# second silkscreen step after silkfix.py, for references that still collide (per a drc report): an ic or relay
# reference goes onto its own package body when it fits there clear of its pads, a passive's reference moves
# to the fab layer (it stays on the assembly drawing). connectors and the rest are left alone.
# usage: silkclean.py <board> <drc.json>
PCB, DRC = sys.argv[1:3]
coll = set()
for x in json.load(open(DRC))['violations']:
    if x['type'] in ('silk_overlap', 'silk_over_copper'):
        for i in x['items']:
            m = re.match(r"Reference field of (\S+)", i['description'])
            if m:
                coll.add(m.group(1))
b = pcbnew.LoadBoard(PCB)
body = fab = 0
for f in b.GetFootprints():
    r = f.GetReference()
    if r not in coll:
        continue
    ref = f.Reference()
    if re.match(r'^(U|K)\d', r):
        keep = (ref.GetPosition(), ref.GetTextAngleDegrees())
        c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
        ref.SetPosition(bb.GetCenter())
        ok = False
        for ang in (0, 90):
            ref.SetTextAngleDegrees(ang)
            t = ref.GetBoundingBox()
            if t.GetWidth() < bb.GetWidth() * 0.95 and t.GetHeight() < bb.GetHeight() * 0.95 and \
                    not any(t.Intersects(p.GetBoundingBox()) for p in f.Pads()):
                ok = True
                break
        if ok:
            body += 1
        else:
            ref.SetPosition(keep[0])
            ref.SetTextAngleDegrees(keep[1])
    elif re.match(r'^(R|C|D|FB|L|Q)\d', r):
        ref.SetLayer(pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab)
        fab += 1
b.Save(PCB)
print('%d ic references onto their bodies, %d passive references to the fab layer, of %d colliding' % (body, fab, len(coll)))
