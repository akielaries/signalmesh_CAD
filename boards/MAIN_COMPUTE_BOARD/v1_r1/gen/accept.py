import collections, json, os, re, shutil, subprocess, sys
# apply per-net add-only items to a board, run the real drc, drop nets that bring new violations or close nothing, repeat
S = '/tmp/claude-1000/s/808217834692/scratchpad'; PY = os.path.expanduser('~/.venvs/mcb/bin/python')
src, deltas_f, ref_f, wd = [os.path.abspath(a) for a in sys.argv[1:5]]; here = os.path.dirname(os.path.abspath(__file__))
deltas = json.load(open(deltas_f)); board = wd + '/MAIN_COMPUTE_BOARD.kicad_pcb'
net_of = lambda s: (re.search(r'\[([^\]]+)\]', s) or [None, ''])[1].split('/')[-1]
def opens(d):
    c = collections.Counter()
    for u in d['unconnected_items']: c[net_of(u['items'][0]['description'])] += 1
    return c
o0 = opens(json.load(open(ref_f))); acc = [n for n in deltas if deltas[n]]; dropped = []
for rnd in range(8):
    json.dump([it for n in acc for it in deltas[n]], open(wd + '/items.json', 'w'))
    subprocess.run([PY, here + '/apply.py', src, wd + '/items.json', board], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copy(S + '/pro.orig', wd + '/MAIN_COMPUTE_BOARD.kicad_pro')
    subprocess.run(['timeout', '400', 'kicad-cli', 'pcb', 'drc', '--refill-zones', '--schematic-parity', '--all-track-errors', '--format', 'json', '-o', wd + '/try.json', 'MAIN_COMPUTE_BOARD.kicad_pcb'], cwd=wd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copy(S + '/pro.orig', wd + '/MAIN_COMPUTE_BOARD.kicad_pro')
    bad = set(subprocess.run(['python3', S + '/newbad.py', ref_f, wd + '/try.json'], capture_output=True, text=True).stdout.split())
    t = json.load(open(wd + '/try.json')); o1 = opens(t)
    drop = [n for n in acc if n in bad or o1[n] > o0[n]]
    outside = bad - set(deltas)
    if outside and not drop:
        # a net outside the batch got hurt (a pour cut in two, a clearance): drop the batch nets with new copper
        # within 3 mm of where the report points
        pts = []
        for u in t['unconnected_items'] + t['violations']:
            if any(net_of(i['description']) in outside for i in u['items']):
                pts += [(i['pos']['x'], i['pos']['y']) for i in u['items']]
        for n in acc:
            for it in deltas[n]:
                x0, y0, x1, y1 = it[3] / 1e6, it[4] / 1e6, it[5] / 1e6, it[6] / 1e6
                if any(min(x0, x1) - 3 < px < max(x0, x1) + 3 and min(y0, y1) - 3 < py < max(y0, y1) + 3 for px, py in pts):
                    drop.append(n); break
    print('round %d: %d nets applied, %d open, offenders: %s%s' % (rnd, len(acc), len(t['unconnected_items']), ' '.join(drop) or '-', (' (outside: %s)' % ' '.join(sorted(bad - set(acc)))) if bad - set(acc) else ''), flush=True)
    if not drop: break
    dropped += drop; acc = [n for n in acc if n not in drop]
json.dump({'kept': acc, 'dropped': dropped}, open(wd + '/accept.json', 'w'))
