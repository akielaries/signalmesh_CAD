import re, sys, uuid
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from schlib import *
# add the c2c link to the sheets in place: gtp lane 2 gets net labels, four 100n coupling caps (C207-C210, the
# references reserved for them) and J21 a14/c14/a16/c16 get the BP_C2C labels
D = sys.argv[1]
def uu(t): return re.sub(r'\(uuid "[^"]+"\)', lambda m: '(uuid "%s")' % uuid.uuid4(), t)
def item_at(s, x, y, kinds=('no_connect', 'symbol', 'global_label')):
    for k in kinds:
        for a, b in blocks(s, k):
            t = s[a:b]
            if k == 'symbol' and a < blocks(s, 'lib_symbols')[0][1]: continue
            m = re.search(r'\(at ([-\d.]+) ([-\d.]+)', t)
            if m and abs(float(m.group(1)) - x) < 0.01 and abs(float(m.group(2)) - y) < 0.01: return a, b
    raise SystemExit('nothing at %s %s' % (x, y))
def label_like(s, tx, ty, name, x, y):
    a, b = item_at(s, tx, ty, ('global_label',)); t = s[a:b]
    old = re.search(r'global_label "([^"]+)"', t).group(1)
    t = t.replace('"%s"' % old, '"%s"' % name).replace('(at %g %g' % (tx, ty), '(at %g %g' % (x, y))
    return uu(t)
def swap(s, x, y, new):
    a, b = item_at(s, x, y, ('no_connect', 'symbol'))
    return s[:a] + new + s[b:]
# gtp sheet
p = D + '/FPGA_GTP.kicad_sch'; s = open(p).read(); pp = pinpos(s, 'U100')
tpl = pp['D5']
for ball, net in (('B6', 'GTP2_TX_P'), ('A6', 'GTP2_TX_N'), ('B10', 'GTP2_RX_P'), ('A10', 'GTP2_RX_N')):
    x, y = pp[ball][:2]; s = swap(s, x, y, label_like(s, tpl[0], tpl[1], net, x, y))
caps = {i['ref']: i for i in instances(s)}; c = caps['C203']; DY = 25.4
busy = [i['ref'] for i in instances(s) if 345 < i['x'] < 400 and 75 < i['y'] < 100]
assert not busy, busy
sym = s[c['a']:c['b']]; add = ''
for k, (top, bot) in enumerate((('GTP2_TX_P', 'BP_C2C_TX_P'), ('GTP2_TX_N', 'BP_C2C_TX_N'), ('BP_C2C_RX_P', 'GTP2_RX_P'), ('BP_C2C_RX_N', 'GTP2_RX_N'))):
    nx = 353.06 + 12.7 * k; dx = nx - c['x']
    t = re.sub(r'\(at ([-\d.]+) ([-\d.]+)', lambda m: '(at %g %g' % (round(float(m.group(1)) + dx, 2), round(float(m.group(2)) + DY, 2)), sym)
    t = t.replace('"C203"', '"C%d"' % (207 + k))
    add += '\t' + uu(t) + '\n'
    add += '\t' + label_like(s, c['x'], c['y'] - 2.54, top, nx, c['y'] - 2.54 + DY) + '\n'
    add += '\t' + label_like(s, c['x'], c['y'] + 2.54, bot, nx, c['y'] + 2.54 + DY) + '\n'
i = s.index('\n\t(sheet_instances') if '\n\t(sheet_instances' in s else s.rindex('\n)')
s = s[:i] + '\n' + add.rstrip('\n') + s[i:]
s = s.replace('Lanes 2/3 and REFCLK1 unused (UG482 table 5-6): RX P/N to GND, TX P/N and REFCLK1 P/N not connected', 'Lane 2 -> backplane C2C (J21 a14/c14 out, a16/c16 in), AC caps both ways. Lane 3 and REFCLK1 unused (UG482 table 5-6)')
open(p, 'w').write(s)
# backplane connector sheet
p = D + '/MEZZ.kicad_sch'; s = open(p).read(); pp = pinpos(s, 'J21')
for pin, net, t in (('a14', 'BP_C2C_TX_P', 'a15'), ('c14', 'BP_C2C_TX_N', 'c15'), ('a16', 'BP_C2C_RX_P', 'a15'), ('c16', 'BP_C2C_RX_N', 'c15')):
    x, y = pp[pin][:2]; s = swap(s, x, y, label_like(s, pp[t][0], pp[t][1], net, x, y))
open(p, 'w').write(s)
print('ok')
