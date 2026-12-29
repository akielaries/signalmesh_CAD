import sys, re, json
# record fpga ball moves in the constraints file, the pinout doc and the generator's move list
# usage: pins_apply.py <board dir> <fpga_pins.json> '<net: [old, new], ...>'
d = sys.argv[1]; PINS = json.load(open(sys.argv[2])); MOVE = json.loads(sys.argv[3])
MOVE = [(k, v[0], v[1]) for k, v in MOVE.items()] if isinstance(MOVE, dict) else [tuple(m) for m in MOVE]  # ordered (net, old, new)
p = d + '/fpga/mcb_pins.xdc'; s = open(p).read()
for net, old, new in MOVE:
    s, n = re.subn(r'(PACKAGE_PIN )%s( +)(IOSTANDARD[^\n]*\[get_ports %s\])' % (old, net.lower()), lambda m: m.group(1) + new.ljust(len(old) + len(m.group(2))) + m.group(3), s)
    assert n == 1, ('xdc', net, old)
open(p, 'w').write(s)
p = d + '/docs/pinout.md'; L = open(p).read().split('\n')
for net, old, new in MOVE:
    i = [k for k, l in enumerate(L) if re.match(r'\| %s \| [^|]* \| %s \|$' % (old, net), l)]; assert len(i) == 1, ('pinout', net, old)
    del L[i[0]]
    fn = PINS[new]; bank = fn.rsplit('_', 1)[1]; row = '| %s | %s | %s |' % (new, fn[3:].rsplit('_', 1)[0], net)
    h = next(k for k, l in enumerate(L) if l.startswith('### bank %s ' % bank)); e = h + 4
    while e < len(L) and L[e].startswith('|'): e += 1
    L.insert(e, row)
open(p, 'w').write('\n'.join(L))
p = d + '/gen/dfpga.py'; s = open(p).read()
if 'FMC_MOVES' not in s:
    s = s.replace("\ndef _pins():", "\n# later lane work: nets moved to other balls, applied in order after the lists above (net, old ball, new ball)\nFMC_MOVES = []\n\ndef _pins():", 1)
    a = "    for b, n in FMC_A_LANES.items():\n        m[b] = n\n"; assert a in s
    s = s.replace(a, a + "    for n, old, new in FMC_MOVES:\n        m.pop(old, None)\n        m[new] = n\n", 1)
m = re.search(r'FMC_MOVES = \[(.*?)\]\n', s, re.S); cur = m.group(1).strip()
add = ', '.join("('%s', '%s', '%s')" % (n, o, w) for n, o, w in MOVE)
s = s[:m.start()] + 'FMC_MOVES = [' + (cur + ',\n             ' if cur else '') + add + ']\n' + s[m.end():]
open(p, 'w').write(s)
print('recorded', len(MOVE), 'moves')
