import json, re, collections, sys
# new real violations of B against A (silk and dangling ignored)
A = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2]))
key = lambda v: (v['type'], tuple(sorted((re.sub(r', length [0-9.]+ mm', '', i['description'])) for i in v['items'])))
a = collections.Counter(key(v) for v in A['violations']); new = []
for v in B['violations']:
    k = key(v)
    if a[k] > 0: a[k] -= 1; continue
    if v['type'].startswith('silk') or 'dangling' in v['type']: continue
    new.append(v)
nets = set()
for v in new:
    for i in v['items']:
        m = re.search(r'\[([^\]]+)\]', i['description'])
        if m and m.group(1) != 'GND': nets.add(m.group(1).split('/')[-1])
print('open', len(B['unconnected_items']), 'new real violations', len(new), dict(collections.Counter(v['type'] for v in new)), 'nets:', ' '.join(sorted(nets))[:400])
for v in new[:int(sys.argv[3]) if len(sys.argv) > 3 else 4]:
    print(' ', v['type'], v['description'][:110], [(i['description'][:44], round(i['pos']['x'], 2), round(i['pos']['y'], 2)) for i in v['items']][:2])
