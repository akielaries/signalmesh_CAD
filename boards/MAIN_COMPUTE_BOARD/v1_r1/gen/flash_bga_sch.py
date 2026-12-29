import sys, re
# swap the flash symbol for the 24-ball part in MCU_IO.kicad_sch and add the symbol to the project library
d = sys.argv[1]
PIN = {'1': 'C2', '6': 'B2', '5': 'D3', '2': 'D2', '3': 'C4', '7': 'D4', '8': 'B4', '4': 'B3'}
FP_OLD, FP_NEW = 'Package_SON:WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm', 'Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm'
DESC_OLD, DESC_NEW = '1Gb 3V quad SPI NOR, WSON-8 8x6 (W25Q01JVZEIQ)', '2Gb 3V quad SPI NOR, 24-ball BGA 6x8 (MX66L2G45GXRI00); RESET# A4 has an internal pull-up and is left open'

def block(lines, i):
    # paren-balanced block starting at line i, returns end index (exclusive)
    depth = 0
    for j in range(i, len(lines)):
        depth += lines[j].count('(') - lines[j].count(')')
        if depth <= 0: return j + 1
    raise SystemExit('unbalanced')

def up(lines, i, head):
    while not lines[i].strip().startswith(head): i -= 1
    return i

def libsym(txt):
    lines = txt.split('\n'); out = []; i = 0
    while i < len(lines):
        if lines[i].strip().startswith('(pin ') and 'line' in lines[i]:
            j = block(lines, i); blk = '\n'.join(lines[i:j])
            if '(name "EP"' in blk: i = j; continue
            blk = re.sub(r'\(number "(\d)"', lambda m: '(number "%s"' % PIN[m.group(1)], blk)
            out.append(blk); i = j; continue
        out.append(lines[i]); i += 1
    t = '\n'.join(out)
    assert DESC_OLD in t and FP_OLD in t
    return t.replace('QSPI_NOR_WSON8', 'QSPI_NOR_BGA24').replace(FP_OLD, FP_NEW).replace(DESC_OLD, DESC_NEW).replace('~{HOLD}/IO3', 'IO3')

# schematic
p = d + '/MCU_IO.kicad_sch'; L = open(p).read().split('\n')
i = [k for k, l in enumerate(L) if l.strip() == '(symbol "MCB:QSPI_NOR_WSON8"']; assert len(i) == 1
j = block(L, i[0]); L[i[0]:j] = libsym('\n'.join(L[i[0]:j])).split('\n')
k = [k for k, l in enumerate(L) if l.strip() == '(lib_id "MCB:QSPI_NOR_WSON8")']; assert len(k) == 1
a = up(L, k[0], '(symbol'); z = block(L, a); inst = '\n'.join(L[a:z])
assert '"U18"' in inst
inst = inst.replace('MCB:QSPI_NOR_WSON8', 'MCB:QSPI_NOR_BGA24').replace('"W25Q01JVZEIQ"', '"MX66L2G45GXRI00"').replace(FP_OLD, FP_NEW).replace('"C6926235"', '"C2802777"')
inst, n9 = re.subn(r'\n\s*\(pin "9"\s*\(uuid "[0-9a-f-]+"\)\s*\)', '', inst); assert n9 == 1
inst = re.sub(r'\(pin "(\d)"', lambda m: '(pin "%s"' % PIN[m.group(1)], inst)
L[a:z] = inst.split('\n')
# gnd symbol that sat on the exposed pad pin
g = [k for k, l in enumerate(L) if l.strip() == '(at 298.45 260.35 0)' and L[k - 1].strip().startswith('(lib_id "power:GND")')]; assert len(g) == 1, g
a = up(L, g[0], '(symbol'); z = block(L, a); del L[a:z]
open(p, 'w').write('\n'.join(L))

# project symbol library
p = d + '/MAIN_COMPUTE_BOARD.kicad_sym'; L = open(p).read().split('\n')
if not any(l.strip() == '(symbol "QSPI_NOR_BGA24"' for l in L):
    i = [k for k, l in enumerate(L) if l.strip() == '(symbol "QSPI_NOR_WSON8"']; assert len(i) == 1
    j = block(L, i[0]); L[j:j] = libsym('\n'.join(L[i[0]:j])).split('\n')
    open(p, 'w').write('\n'.join(L))
print('schematic and library updated')
