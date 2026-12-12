import re
import sys

from sx import netlist

# connector pinouts straight from the schematic netlist, so the doc cannot drift from the design.
# small connectors: pin -> net. large ones (mezzanine, backplane): net -> pins, unconnected pins left out.
# usage: conndoc.py <out.net> <connectors.md>
NET, OUT = sys.argv[1:3]
nets, comps = netlist(NET)
pins = {}
for n, nodes in nets.items():
    for r, p in nodes:
        pins.setdefault(r, {})[p] = n
key = lambda p: [(0, int(x), '') if x.isdigit() else (1, 0, x) for x in re.findall(r'\d+|\D+', p)]
nc = lambda n: n.startswith('unconnected-') or n == ''
short = lambda n: n.split('/')[-1] if n.startswith('/') else n
refs = sorted((r for r in comps if re.match(r'^J\d+$', r)), key=lambda r: int(r[1:]))
out = ['# connector pinouts', '',
       'Generated from the schematic by `gen/conndoc.py`. Pins not listed are unconnected.', '']
out += ['| ref | connector | signal pins |', '|---|---|---|']
for r in refs:
    used = [p for p, n in pins.get(r, {}).items() if not nc(n)]
    out.append('| [%s](#%s) | %s | %d of %d |' % (r, r.lower(), comps[r][0], len(used), len(pins.get(r, {}))))
for r in refs:
    pp = pins.get(r, {})
    used = {p: n for p, n in pp.items() if not nc(n)}
    out += ['', '## %s' % r, '', comps[r][0], '']
    if not used:
        out.append('No connected pins.')
        continue
    if len(pp) <= 26:
        out += ['| pin | net |', '|---|---|']
        out += ['| %s | %s |' % (p, short(used[p]) if p in used else '-') for p in sorted(pp, key=key)]
    else:
        by = {}
        for p, n in used.items():
            by.setdefault(short(n), []).append(p)
        power = [n for n in by if re.match(r'^(GND|\+|VADJ$|VBUS|VCC)', n)]
        out += ['| net | pins |', '|---|---|']
        for n in sorted(power, key=lambda n: (n != 'GND', n)):
            ps = sorted(by[n], key=key)
            out.append('| %s | %s |' % (n, ', '.join(ps) if len(ps) <= 12 else '%d pins (%s ... %s)' % (len(ps), ps[0], ps[-1])))
        for n in sorted((n for n in by if n not in power), key=lambda n: key(sorted(by[n], key=key)[0])):
            out.append('| %s | %s |' % (n, ', '.join(sorted(by[n], key=key))))
open(OUT, 'w').write('\n'.join(out) + '\n')
print('%d connectors written to %s' % (len(refs), OUT))
