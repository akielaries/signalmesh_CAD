import sys, re, json
# move fpga nets to other balls in FPGA_BANKS.kicad_sch: the global label goes to the new pin, the no-connect flag to the old one
path = sys.argv[1]; MOVE = json.loads(sys.argv[2])  # net: [old, new], or an ordered list of [net, old, new]
MOVE = [(k, v[0], v[1]) for k, v in MOVE.items()] if isinstance(MOVE, dict) else [tuple(m) for m in MOVE]  # ordered (net, old, new)
L = open(path).read().split('\n')
def block(i):
    d = 0
    for j in range(i, len(L)):
        d += L[j].count('(') - L[j].count(')')
        if d <= 0: return j + 1
def num(s): return [float(v) for v in re.findall(r'-?\d+\.?\d*', s)]
# pin geometry from the embedded library symbol, per unit
pins = {}; unit = None
i0 = next(i for i, l in enumerate(L) if l.strip() == '(symbol "FPGA_Xilinx_Artix7:XC7A100T-FGG484"'); i1 = block(i0)
i = i0
while i < i1:
    m = re.match(r'\s*\(symbol "XC7A100T-FGG484_(\d+)_\d+"', L[i])
    if m: unit = int(m.group(1))
    if L[i].strip().startswith('(pin '):
        j = block(i); t = ' '.join(L[i:j]); at = num(re.search(r'\(at ([^)]*)\)', t).group(1)); n = re.search(r'\(number "([^"]+)"', t).group(1)
        pins[n] = (unit, at[0], at[1], int(at[2])); i = j; continue
    i += 1
inst = {}
for i, l in enumerate(L):
    if l.strip() == '(lib_id "FPGA_Xilinx_Artix7:XC7A100T-FGG484")':
        at = num(L[i + 1]); u = next(int(re.search(r'\d+', L[k]).group()) for k in range(i, i + 8) if L[k].strip().startswith('(unit'))
        inst[u] = (at[0], at[1])
def end(ball):
    u, px, py, a = pins[ball]; sx, sy = inst[u]
    return round(sx + px, 2), round(sy - py, 2), a
def same(l, x, y):
    v = num(l); return l.strip().startswith('(at') and abs(v[0] - x) < 0.006 and abs(v[1] - y) < 0.006
def fmt(v): return ('%.2f' % v).rstrip('0').rstrip('.')
for net, old, new in MOVE:
    xo, yo, ao = end(old); xn, yn, an = end(new)
    lab = [i for i, l in enumerate(L) if l.strip() == '(global_label "%s"' % net and any(same(L[k], xo, yo) for k in range(i, i + 4))]
    nc = [i for i, l in enumerate(L) if l.strip() == '(no_connect' and same(L[i + 1], xn, yn)]
    assert len(lab) == 1 and len(nc) == 1, (net, old, new, lab, nc)
    a, z = lab[0], block(lab[0])
    for k in range(a, z):
        if same(L[k], xo, yo):
            ang = 0 if an == 180 else 180
            L[k] = L[k][:len(L[k]) - len(L[k].lstrip())] + '(at %s %s %d)' % (fmt(xn), fmt(yn), ang)
        if ao != an and 'justify' in L[k]: L[k] = L[k].replace('left', 'RIGHT').replace('right', 'left').replace('RIGHT', 'right')
    k = nc[0] + 1; L[k] = L[k][:len(L[k]) - len(L[k].lstrip())] + '(at %s %s)' % (fmt(xo), fmt(yo))
    print('  %s %s -> %s' % (net, old, new))
open(path, 'w').write('\n'.join(L))
