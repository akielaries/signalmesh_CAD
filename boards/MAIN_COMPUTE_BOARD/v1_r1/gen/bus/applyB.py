import pcbnew, sys, json
# give the fpga balls their planned nets; nets left without a ball take a spare one
src, plan, dst = sys.argv[1:4]
b = pcbnew.LoadBoard(src); d = json.load(open(plan))
u = b.FindFootprintByReference('U100'); s = b.FindFootprintByReference('U11')
sn = {p.GetNetname() for p in s.Pads()}
pads = {p.GetNumber(): p for p in u.Pads()}
cur = {p.GetNetname(): k for k, p in pads.items() if p.GetNetname() in sn and p.GetNetname() not in ('', 'GND') and not p.GetNetname().startswith('+')}
new = dict(d['renet'])
taken = set(new)
home = {n: (d['placed'][n]['ball'] if n in d['placed'] else None) for n in cur}
spare = sorted(k for k, p in pads.items() if p.GetNetname().startswith('unconnected') and p.GetPosition().x / 1e6 >= 121 and k not in taken)
moved = {}
for n, k in cur.items():
    if home[n] is None and k in taken:
        # its ball went to another net: take a spare, nearest first
        x, y = pads[k].GetPosition().x, pads[k].GetPosition().y
        spare.sort(key=lambda q: abs(pads[q].GetPosition().x - x) + abs(pads[q].GetPosition().y - y))
        q = spare.pop(0); new[q] = n; taken.add(q); moved[n.split('/')[-1]] = q
vac = [k for n, k in cur.items() if k not in new and (home[n] not in (None, k) or n.split('/')[-1] in moved)]
for k, n in new.items(): pads[k].SetNet(b.FindNet(n))
for k in vac: pads[k].SetNetCode(0)
b.Save(dst)
json.dump(dict(balls={n: (home[n] or moved.get(n.split('/')[-1]) or cur[n]) for n in cur}), open(dst + '.balls.json', 'w'), indent=0)
print('balls re-assigned', len(new), 'vacated', len(vac), 'homeless nets given a spare ball:', moved)
