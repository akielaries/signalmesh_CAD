import re
import sys

# carry edits made on a down-converted (10.0 format) copy back into the user's KiCad 10.99 board, as exact
# text edits: footprints whose position / rotation changed get their (transform ...) and pad / property
# angles updated; top-level segments / vias / arcs that disappeared are deleted by uuid; new ones are copied
# in verbatim (same syntax in both formats). everything else in the 10.99 file is left byte for byte.
# usage: port99.py <before.kicad_pcb (10.0)> <after.kicad_pcb (10.0)> <board (10.99)> <out (10.99)>
BEFORE, AFTER, SRC, OUT = sys.argv[1:5]


def blocks(t, kind):
    # top-level (tab-indented) blocks of a kind: {uuid: (start, end, text)}
    out = {}
    for m in re.finditer(r'\n\t\(%s\b' % kind, t):
        s = m.start() + 1
        depth, i, q = 0, s, False
        while True:
            c = t[i]
            if c == '"' and t[i - 1] != '\\':
                q = not q
            elif not q and c == '(':
                depth += 1
            elif not q and c == ')':
                depth -= 1
                if depth == 0:
                    break
            i += 1
        txt = t[s:i + 1]
        u = re.search(r'\n\t\t\(uuid "([^"]+)"\)', txt)
        if u:
            out[u.group(1)] = (s, i + 1, txt)
    return out


def fp_pose(txt):
    m = re.search(r'\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', txt)
    if m:
        return float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)
    m = re.search(r'\(transform\s*\(translate ([-\d.]+) ([-\d.]+)\)\s*\(rotate ([-\d.]+)\)', txt)
    return float(m.group(1)), float(m.group(2)), float(m.group(3))


def sub_ats(txt):
    # (key, at-text) for the footprint's pads and properties, in order
    out = []
    for m in re.finditer(r'\n\t\t\((pad "[^"]*"|property "[^"]*")[^\n]*\n\t\t\t\(at ([^)]*)\)', txt):
        out.append((m.group(1), m.group(2)))
    return out


b, a, s = open(BEFORE).read(), open(AFTER).read(), open(SRC).read()
fb, fa, fs = blocks(b, 'footprint'), blocks(a, 'footprint'), blocks(s, 'footprint')
edits = []           # (start, end, new text) on the 10.99 source
moved = 0
for u, (_, _, ta) in fa.items():
    if u not in fb or u not in fs:
        continue
    pb, pa = fp_pose(fb[u][2]), fp_pose(ta)
    if max(abs(pb[0] - pa[0]), abs(pb[1] - pa[1]), abs(pb[2] - pa[2])) < 1e-6:
        continue
    st, en, ts = fs[u]
    new = re.sub(r'\(translate [-\d.]+ [-\d.]+\)', '(translate %s %s)' % (('%.6f' % pa[0]).rstrip('0').rstrip('.'), ('%.6f' % pa[1]).rstrip('0').rstrip('.')), ts, count=1)
    new = re.sub(r'\(rotate [-\d.]+\)', '(rotate %s)' % (('%.6f' % pa[2]).rstrip('0').rstrip('.')), new, count=1)
    # pad and property positions / angles as the 10.0 copy has them after the move
    ats = dict(sub_ats(ta))
    def fix(m):
        k = m.group(1)
        return m.group(0) if k not in ats else m.group(0)[:m.start(2) - m.start(0)] + ats[k] + m.group(0)[m.end(2) - m.start(0):]
    new = re.sub(r'\n\t\t\((pad "[^"]*"|property "[^"]*")[^\n]*\n\t\t\t\(at ([^)]*)\)', fix, new)
    edits.append((st, en, new))
    moved += 1
removed = added = 0
appended = []
changed = 0
for kind in ('segment', 'via', 'arc'):
    kb, ka, ks = blocks(b, kind), blocks(a, kind), blocks(s, kind)
    for u in kb:
        if u not in ka and u in ks:
            st, en, _ = ks[u]
            # also swallow the newline before the block
            edits.append((st - 1, en, ''))
            removed += 1
    for u, (_, _, ta) in ka.items():
        if u not in kb:
            appended.append(ta)
            added += 1
        elif u in ks and ta != kb[u][2]:
            # edited in place on the copy (e.g. an endpoint snapped): replace the block
            st, en, _ = ks[u]
            edits.append((st, en, ta.lstrip('\n')))
            changed += 1
# new copper zones (not rule areas); a zone that disappeared on the copy and exists here is deleted
zb, za, zs = blocks(b, 'zone'), blocks(a, 'zone'), blocks(s, 'zone')
for u, (_, _, ta) in za.items():
    if u not in zb and '(keepout' not in ta:
        appended.append(ta.replace('(fill\n', '(fill yes\n'))
        added += 1
for u, (_, _, ta) in za.items():
    if u in zb and u in zs and '(keepout' not in ta:
        pa = re.search(r'\(polygon\s*\(pts.*?\)\s*\)', ta, re.S).group(0)
        pb = re.search(r'\(polygon\s*\(pts.*?\)\s*\)', zb[u][2], re.S).group(0)
        if pa != pb:
            st, en, ts_ = zs[u]
            m = re.search(r'\(polygon\s*\(pts.*?\)\s*\)', ts_, re.S)
            edits.append((st + m.start(), st + m.end(), pa))
            changed += 1
for u in zb:
    if u not in za and u in zs:
        st, en, _ = zs[u]
        edits.append((st - 1, en, ''))
        removed += 1
edits.sort(key=lambda e: e[0])
out, pos = [], 0
for st, en, new in edits:
    assert st >= pos, 'overlapping edits'
    out.append(s[pos:st])
    out.append(new)
    pos = en
out.append(s[pos:])
res = ''.join(out)
k = res.rstrip().rfind(')')
res = res[:k].rstrip('\n') + ('\n' + '\n'.join(appended) if appended else '') + '\n' + res[k:]
open(OUT, 'w').write(res)
print('ported: %d footprints moved, %d items removed, %d added, %d edited' % (moved, removed, added, changed))
