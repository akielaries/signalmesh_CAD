#!/usr/bin/env python3
# ci only: kicad 10.0 cannot open boards saved by a newer (10.99 / nightly) pcbnew. for rendering, rewrite
# such a board in place into the 10.0 dialect: footprint (transform (translate x y) (rotate r) (scale 1 1))
# becomes (at x y r) and the file version drops to one 10.0 reads. everything else is unchanged. keep-out
# zones inside footprints are stored in footprint coordinates by 10.99 and end up misplaced; they do not
# plot, so renders are unaffected. never run this on a working copy you mean to keep.
# usage: downconv.py <board.kicad_pcb> ...
import re
import sys

NEW = 20260206     # the format kicad 10.0 writes; newer files get converted
pat = re.compile(r'\(transform\s*\(translate ([-\d.]+) ([-\d.]+)\)\s*\(rotate ([-\d.]+)\)\s*\(scale 1 1\)\s*\)')
for path in sys.argv[1:]:
    t = open(path).read()
    m = re.search(r'\(version (\d+)\)', t)
    if not m or int(m.group(1)) <= NEW:
        continue
    t2 = pat.sub(lambda m: '(at %s %s%s)' % (m.group(1), m.group(2), '' if float(m.group(3)) == 0 else ' ' + m.group(3)), t)
    t2 = re.sub(r'\(version \d+\)', '(version %d)' % NEW, t2, count=1)
    open(path, 'w').write(t2)
    print('downconv: %s (version %s -> %d for kicad 10.0)' % (path, m.group(1), NEW))
