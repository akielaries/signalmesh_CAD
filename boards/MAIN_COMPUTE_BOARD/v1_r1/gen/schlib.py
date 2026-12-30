import re
# minimal reader for the generated sheets: symbol instances and their pin positions on the sheet
def blocks(s, head):
    out = []; i = 0
    while True:
        i = s.find('\n\t(' + head, i)
        if i < 0: return out
        d = 0; j = i + 2
        while True:
            c = s[j]
            if c == '(': d += 1
            elif c == ')':
                d -= 1
                if d == 0: break
            elif c == '"':
                j = s.index('"', j + 1)
                while s[j - 1] == '\\': j = s.index('"', j + 1)
            j += 1
        out.append((i + 1, j + 1)); i = j
def libpins(s):
    lib = s[s.index('(lib_symbols'):]
    pins = {}
    for m in re.finditer(r'\(symbol "([^"]+)_(\d+)_(\d+)"', lib):
        name, unit = m.group(1), int(m.group(2))
        j = m.end(); nxt = re.search(r'\n\t\t\t?\(symbol "', lib[j:]); seg = lib[j:j + nxt.start()] if nxt else lib[j:j + 200000]
        for p in re.finditer(r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(name "([^"]*)".*?\(number "([^"]*)"', seg, re.S):
            pins.setdefault(name, {})[p.group(5)] = (unit, float(p.group(1)), float(p.group(2)), int(p.group(3)), p.group(4))
    return pins
def instances(s):
    cut = s.index('(lib_symbols'); end = blocks(s, 'lib_symbols')[0][1]
    out = []
    for a, b in blocks(s, 'symbol'):
        if a < end: continue
        t = s[a:b]
        lid = re.search(r'\(lib_id "([^"]+)"', t).group(1); at = re.search(r'\(at ([-\d.]+) ([-\d.]+) (\d+)\)', t)
        unit = int(re.search(r'\(unit (\d+)\)', t).group(1)); ref = re.search(r'\(property "Reference" "([^"]+)"', t).group(1)
        mir = re.search(r'\(mirror (\w+)\)', t)
        out.append(dict(a=a, b=b, lib=lid, x=float(at.group(1)), y=float(at.group(2)), rot=int(at.group(3)), unit=unit, ref=ref, mirror=mir.group(1) if mir else None))
    return out
def pinpos(s, ref):
    lp = libpins(s); res = {}
    for i in instances(s):
        if i['ref'] != ref: continue
        nm = i['lib'].split(':')[-1]
        for num, (u, px, py, ang, name) in lp.get(nm, lp.get(i['lib'], {})).items():
            if u not in (0, i['unit']): continue
            assert i['rot'] == 0 and not i['mirror'], (ref, i['rot'], i['mirror'])
            res[num] = (round(i['x'] + px, 2), round(i['y'] - py, 2), ang, name)
    return res
