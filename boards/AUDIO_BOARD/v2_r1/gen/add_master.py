import atexit
import collections
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from sx import netlist  # noqa: E402

# master card features (mute relays, level meters, clip leds, mono switch) added to the finished board. starts
# from a copy of the installed board and changes only the master card: pads whose net the schematic changed
# get the new net and lose the copper that now leads to the wrong place, the new parts go into the empty bottom
# lane, the regular copper (meter leds, ground vias) is scripted and the plugin router does the rest. the fx
# card is not touched. every step that loads a board runs in its own process
# usage: add_master.py <out.net> <installed board> <work dir>
#        add_master.py place <out.net> <board in> <board out>      (one process, one board)
REPO = os.path.join(HERE, '..')
ROUTER = os.path.expanduser('~/.local/share/kicad/10.0/3rdparty/plugins/com_github_drandyhaas_kicadroutingtools/'
                            'py_router/route.py')
ADDONLY = os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen', 'addonly.py')
PY = sys.executable
O = (10.0, 10.0)                        # master card origin on the panel
FX_Y = 110.5                            # everything below this panel y is the fx card
# nets that had copper before this script: never taken up whole
ORIGINAL = ('LINE_L', 'LINE_R', 'BUF_L', 'BUF_R', 'VOL_L', 'VOL_R', '+5V', '-5V', '12V', 'GND')


def keep_pro(board):
    # pcbnew and kicad-cli write their defaults over the project file beside a board: put the repo's back
    shutil.copy(os.path.join(REPO, 'AUDIO_BOARD.kicad_pro'), os.path.splitext(board)[0] + '.kicad_pro')


def drc(board, report, refill=True):
    keep_pro(board)
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors',
                    '--schematic-parity'] + (['--refill-zones', '--save-board'] if refill else []) + ['-o', report, board],
                   check=False, capture_output=True)
    keep_pro(board)
    return json.load(open(report))


def route(board, out, nets, log):
    keep_pro(board)
    run = subprocess.run([PY, ROUTER, board, '--output', out, '--nets'] + nets
                         + ['--layers', 'F.Cu', 'In2.Cu', 'B.Cu', '--track-width', '0.2', '--clearance', '0.2',
                            '--via-size', '0.6', '--via-drill', '0.3', '--grid-step', '0.05', '--max-ripup', '0',
                            '--escalation', 'off', '--strict-sizes', '--keep-input-copper', '--no-fix-drc-settings',
                            '--power-nets', 'MASTER_+5VD', '--power-nets-widths', '0.4'],
                         env=dict(os.environ, KICAD_IMPROVEMENT_GATE='0'), capture_output=True, text=True)
    open(log, 'w').write(run.stdout + run.stderr)
    keep_pro(board)
    return os.path.exists(out)


def main():
    net_file, installed, work = sys.argv[1:4]
    os.makedirs(work, exist_ok=True)
    board = os.path.join(work, 'AUDIO_BOARD.kicad_pcb')
    stage = os.path.join(work, 'stage1.kicad_pcb')
    shutil.copy(installed, os.path.join(work, 'installed.kicad_pcb'))
    keep_pro(stage)
    subprocess.run([PY, __file__, 'place', net_file, installed, stage], check=True)
    keep_pro(stage)
    # the rest of the new connections go to the plugin router. it may take away copper it did not lay, so only
    # its new items are merged back into the placed board
    opened = json.load(open(stage + '.nets.json'))
    routed = os.path.join(work, 'routed.kicad_pcb')
    before, after = stage + '.before.json', stage + '.after.json'
    subprocess.run([PY, ADDONLY, 'dump', stage, before], check=True)
    if route(stage, routed, opened, os.path.join(work, 'route.log')):
        subprocess.run([PY, ADDONLY, 'dump', routed, after], check=True)
        subprocess.run([PY, ADDONLY, 'add', stage, before, after, board], check=True)
    else:
        shutil.copy(stage, board)
    keep_pro(board)
    # the router leaves a few ends that lead nowhere on the master card: take them away and check again
    for _ in range(4):
        rep = drc(board, os.path.join(work, 'drc.json'))
        loose = [v for v in rep.get('violations', []) if v['type'] in ('track_dangling', 'via_dangling')
                 and v['items'][0]['pos']['y'] < FX_Y]
        if not loose:
            break
        subprocess.run([PY, __file__, 'clean', board, os.path.join(work, 'drc.json')], check=True)
    # a net the router got wrong (crossing or too close to another) is taken up and routed again on its own
    BAD = ('tracks_crossing', 'clearance', 'shorting_items')
    for k in range(3):
        bad = set()
        for v in rep.get('violations', []):
            if v['type'] in BAD and v['items'][0]['pos']['y'] < FX_Y:
                names = [re.search(r'\[([^\]]*)\]', i['description']).group(1) for i in v['items']]
                names = [n for n in names if n in opened and n not in ORIGINAL]
                bad.update(names[:1])
        if not bad:
            break
        print('routing again: %s' % ' '.join(sorted(bad)))
        subprocess.run([PY, __file__, 'rip', board, ','.join(sorted(bad))], check=True)
        again = os.path.join(work, 'again%d.kicad_pcb' % k)
        subprocess.run([PY, ADDONLY, 'dump', board, before], check=True)
        if route(board, again, sorted(bad), os.path.join(work, 'route_again%d.log' % k)):
            subprocess.run([PY, ADDONLY, 'dump', again, after], check=True)
            subprocess.run([PY, ADDONLY, 'add', board, before, after, board], check=True)
        rep = drc(board, os.path.join(work, 'drc.json'))
    for _ in range(3):
        loose = [v for v in rep.get('violations', []) if v['type'] in ('track_dangling', 'via_dangling')
                 and v['items'][0]['pos']['y'] < FX_Y]
        if not loose:
            break
        subprocess.run([PY, __file__, 'clean', board, os.path.join(work, 'drc.json')], check=True)
        rep = drc(board, os.path.join(work, 'drc.json'))
    # the zones are refilled on both cards: the fill saved with the installed board was older than its last
    # copper changes (168 clearance and 83 hole clearance errors on the fx card without a refill)
    count = collections.Counter(v['type'] for v in rep.get('violations', []))
    print('drc: %s' % dict(count))
    print('unconnected: %d, parity: %d' % (len(rep.get('unconnected_items', [])), len(rep.get('schematic_parity', []))))




def clean(board, report):
    # removes the master card's dangling tracks and vias that the check found, matched by net and position
    import pcbnew
    b = pcbnew.LoadBoard(board)
    rep = json.load(open(report))
    want = []
    for v in rep.get('violations', []):
        if v['type'] not in ('track_dangling', 'via_dangling') or v['items'][0]['pos']['y'] >= FX_Y:
            continue
        it = v['items'][0]
        n = re.search(r'\[([^\]]*)\]', it['description']).group(1)
        want.append((n, it['pos']['x'], it['pos']['y'], v['type'] == 'via_dangling'))
    gone = 0
    for t in list(b.Tracks()):
        pts = [t.GetPosition()] if t.GetClass() == 'PCB_VIA' else [t.GetStart(), t.GetEnd()]
        for n, x, y, is_via in want:
            if (t.GetClass() == 'PCB_VIA') == is_via and t.GetNetname().split('/')[-1] == n.split('/')[-1] and \
                    any(abs(p.x / 1e6 - x) < 0.01 and abs(p.y / 1e6 - y) < 0.01 for p in pts):
                b.Remove(t)
                gone += 1
                break
    b.Save(board)
    keep_pro(board)
    print('removed %d dangling items' % gone)


def rip(board, names):
    # takes away all master copper of the given nets (nets this script added, so none of it is hand made)
    import pcbnew
    b = pcbnew.LoadBoard(board)
    names = set(names.split(','))
    gone = [t for t in b.Tracks() if t.GetNetname() in names and t.GetPosition().y / 1e6 < FX_Y]
    for t in gone:
        b.Remove(t)
    b.Save(board)
    keep_pro(board)
    print('took up %d items' % len(gone))


if len(sys.argv) > 1 and sys.argv[1] == 'rip':
    rip(*sys.argv[2:4])
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == 'clean':
    clean(*sys.argv[2:4])
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] != 'place':
    main()
    sys.exit(0)

# ---- placing: one process, one board ----
import numpy as np  # noqa: E402
import pcbnew  # noqa: E402
from shapely.geometry import LineString, Point, box as rect  # noqa: E402
from shapely.strtree import STRtree  # noqa: E402

NET, SRC, DST = sys.argv[2:5]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round((x + O[0]) * MM)), int(round((y + O[1]) * MM)))
FPDIR = '/usr/share/kicad/footprints/'
LIBDIR = {'my_footprints': '/home/akiel/trunk/pub/my_footprints', 'AUDIO_BOARD': os.path.join(REPO, 'AUDIO_BOARD.pretty')}
GRID = 0.5
GAP = 0.5               # courtyard to courtyard
CLR = 0.2               # copper to copper
W_SIG, W_PWR = 0.25, 0.4
VIA_D, VIA_HOLE = 0.6, 0.3
F, B2, IN2, BK = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
# names for the master card's labelled silkscreen blocks
NAME = {'U42': 'DRIVE', 'U40': 'DRIVE VCA', 'U41': 'DRIVE BYPASS', 'U800': 'LFO OTA', 'U801': 'LFO', 'U802': 'TREM MOD',
        'U803': 'TREM CV', 'U804': 'TREM VCA', 'U805': 'TREMOLO', 'U806': 'TREM BYPASS', 'U2': 'MASTER IN',
        'U3': 'IN BUFFER', 'U80': 'OUTPUT', 'U9': '+5V REG', 'U10': '-5V PUMP', 'U22': '3V3',
        'U900': 'MONO SUM', 'U901': 'MONO SWITCH', 'U920': 'PEAK DET', 'U921': 'METER L', 'U922': 'METER R',
        'U950': 'CLIP L', 'U951': 'CLIP R', 'Q980': 'MUTE DELAY', 'K980': 'LINE MUTE', 'K981': 'PHONES MUTE'}

# the new netlist, with each part's sheet path for the footprint's link to its symbol
nets, comps = netlist(NET)
txt = open(NET).read()
info = {}
HINT = {}               # cap -> the ic the schematic says it decouples
SHEET = {}              # part -> its datasheet link
for m in re.finditer(r'\(comp\s*\(ref "([^"]+)"\)(.*?)\n\t\t\)', txt, re.S):
    blk = m.group(2)
    sp = re.search(r'\(sheetpath\s*\(names "([^"]*)"\)\s*\(tstamps "([^"]*)"\)', blk)
    ts = re.findall(r'\(tstamps "([^"]*)"\)', blk)
    info[m.group(1)] = (sp.group(1).strip('/') if sp else '', (sp.group(2) if sp else '/') + ts[-1])
    dec = re.search(r'\(name "Decouples"\)\s*"([^"]+)"', blk)
    if dec:
        HINT[m.group(1)] = dec.group(1)
    ds = re.search(r'\(datasheet "([^"]*)"\)', blk)
    if ds:
        SHEET[m.group(1)] = ds.group(1)
pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
master = {r for r in comps if info[r][0] == 'MASTER'}

b = pcbnew.LoadBoard(SRC)
fps = {f.GetReference(): f for f in b.GetFootprints()}
netobj = {}


def net(n):
    if n not in netobj:
        ni = b.FindNet(n)
        if ni is None:
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
        netobj[n] = ni
    return netobj[n]


local = lambda p: (p.x / MM - O[0], p.y / MM - O[1])

# ---- 1. pads whose net changed, and the copper that now leads to the wrong place ----
changed = []
for ref in sorted(master & set(fps)):
    for p in fps[ref].Pads():
        want = pin_net.get((ref, p.GetNumber()))
        if want is not None and want != p.GetNetname():
            changed.append((ref, p.GetNumber(), p.GetNetname(), want, p))
removed = collections.defaultdict(list)
# pads and copper are listed once, before anything is taken away
allpads = [q for f in fps.values() for q in f.Pads()]
alltracks = [t for t in b.Tracks() if t.GetPosition().y / MM < FX_Y]


def touches(t, pt, layer_ok):
    return layer_ok and t.HitTest(pt, 0)


for ref, num, old, new, pad in changed:
    items = [t for t in alltracks if t.GetNetname() == old]
    pads = [q for q in allpads if q.GetNetname() == old and q is not pad]
    gone = set()

    def on_pad(pt, layer, pads=pads):
        return any(q.HitTest(pt) and (layer is None or q.IsOnLayer(layer)) for q in pads)

    def ends(t):
        if t.GetClass() == 'PCB_VIA':
            return [(t.GetPosition(), None)]
        return [(t.GetStart(), t.GetLayer()), (t.GetEnd(), t.GetLayer())]

    def held(pt, layer, me, keep):
        # copper at pt on that layer that is not me and still there
        if on_pad(pt, layer):
            return True
        for o in keep:
            if o is me:
                continue
            if o.GetClass() == 'PCB_VIA':
                if layer is None or o.IsOnLayer(layer):
                    if o.HitTest(pt, 0):
                        return True
            elif (layer is None or o.GetLayer() == layer) and o.HitTest(pt, 0):
                return True
        return False

    # what touches the pad goes, then whatever that leaves hanging. items by their index in the list
    gone = set()
    for i, t in enumerate(items):
        if any(pad.HitTest(pt) and (layer is None or pad.IsOnLayer(layer)) for pt, layer in ends(t)):
            gone.add(i)
    grew = True
    while grew:
        grew = False
        keep = [t for i, t in enumerate(items) if i not in gone]
        for i, t in enumerate(items):
            if i in gone:
                continue
            near_gone = any(items[g].HitTest(pt, 0) for g in gone for pt, _ in ends(t)) or any(
                t.HitTest(pt, 0) for g in gone for pt, _ in ends(items[g]))
            if not near_gone:
                continue
            if t.GetClass() == 'PCB_VIA':
                links = sum(1 for o in keep if o is not t and o.GetClass() != 'PCB_VIA' and
                            any(t.HitTest(pt, 0) for pt, _ in ends(o)))
                if links < 2 and not on_pad(t.GetPosition(), None):
                    gone.add(i)
                    grew = True
            elif not all(held(pt, layer, t, keep) for pt, layer in ends(t)):
                gone.add(i)
                grew = True
    pad.SetNet(net(new))
    for t in [items[i] for i in sorted(gone)]:
        removed[old].append((t.GetClass(), b.GetLayerName(t.GetLayer()) if t.GetClass() != 'PCB_VIA' else 'via'))
        b.Remove(t)

# ---- 2. the new parts ----
geo = {}
new = sorted(r for r in master if r not in fps)
for ref in new:
    val, fpid = comps[ref]
    lib, name = fpid.split(':', 1)
    f = pcbnew.FootprintLoad(LIBDIR.get(lib, FPDIR + lib + '.pretty'), name)
    f.SetReference(ref)
    f.SetValue(val)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetPath(pcbnew.KIID_PATH(info[ref][1]))
    # the symbol's fields, so the new parts agree with the schematic
    if SHEET.get(ref):
        f.SetField('Datasheet', SHEET[ref])
    if ref in HINT:
        f.SetField('Decouples', HINT[ref])
    f.SetPosition(pcbnew.VECTOR2I(0, 0))
    b.Add(f)
    xs, ys = [], []
    for g in f.GraphicalItems():
        if g.GetLayer() == pcbnew.F_CrtYd:
            r = g.GetBoundingBox()
            xs += [r.GetLeft() / MM, r.GetRight() / MM]
            ys += [r.GetTop() / MM, r.GetBottom() / MM]
    pads = []
    for p in f.Pads():
        n = pin_net.get((ref, p.GetNumber()))
        if n:
            p.SetNet(net(n))
        bb = p.GetBoundingBox()
        pads.append((p.GetNumber(), p.GetPosition().x / MM, p.GetPosition().y / MM, bb.GetWidth() / MM / 2,
                     bb.GetHeight() / MM / 2, n, p.GetDrillSize().x > 0))
    geo[ref] = dict(crt=(min(xs), min(ys), max(xs), max(ys)), pads=pads)
    fps[ref] = f


def rotp(x, y, rot):
    return {0: (x, y), 90: (y, -x), 180: (-x, -y), 270: (-y, x)}[rot % 360]


def court(ref, x, y, rot):
    x0, y0, x1, y1 = geo[ref]['crt']
    pts = [rotp(a, c, rot) for a in (x0, x1) for c in (y0, y1)]
    return (x + min(p[0] for p in pts), y + min(p[1] for p in pts), x + max(p[0] for p in pts), y + max(p[1] for p in pts))


def pads_at(ref, x, y, rot):
    out = []
    for num, px, py, hw, hh, n, hole in geo[ref]['pads']:
        qx, qy = rotp(px, py, rot)
        w, h = (hh, hw) if rot % 180 else (hw, hh)
        out.append((num, n, x + qx, y + qy, w, h, hole))
    return out


# what is already on the master card: courtyards, and copper per layer with its net
def obstacles():
    crt, cu = [], collections.defaultdict(list)
    for ref, f in fps.items():
        if ref in geo:
            continue
        if f.GetPosition().y / MM > FX_Y:
            continue
        c = f.GetCourtyard(pcbnew.F_CrtYd)
        bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
        (x0, y0), (x1, y1) = local(bb.GetOrigin()), local(bb.GetEnd())
        crt.append(rect(x0, y0, x1, y1))
        for p in f.Pads():
            q = p.GetBoundingBox()
            (a, c_), (z, d) = local(q.GetOrigin()), local(q.GetEnd())
            shape = rect(a, c_, z, d)
            for ly in (F, IN2, BK):
                if p.IsOnLayer(ly):
                    cu[ly].append((shape, p.GetNetname()))
            if p.GetDrillSize().x > 0:
                cu['hole'].append((Point(*local(p.GetPosition())).buffer(p.GetDrillSize().x / MM / 2), ''))
    for t in b.Tracks():
        if t.GetPosition().y / MM > FX_Y:
            continue
        if t.GetClass() == 'PCB_VIA':
            s = Point(*local(t.GetPosition())).buffer(t.GetWidth(F) / MM / 2)
            for ly in (F, IN2, BK):
                cu[ly].append((s, t.GetNetname()))
            cu['hole'].append((Point(*local(t.GetPosition())).buffer(t.GetDrill() / MM / 2), ''))
        else:
            s = LineString([local(t.GetStart()), local(t.GetEnd())]).buffer(t.GetWidth() / MM / 2)
            cu[t.GetLayer()].append((s, t.GetNetname()))
    return crt, cu


placed = {}
crt_list, cu_list = [], {}


def rebuild():
    global crt_list, cu_list, crt_tree, cu_tree
    crt_list, cu = obstacles()
    for ref, (x, y, rot) in placed.items():
        c = court(ref, x, y, rot)
        crt_list.append(rect(*c))
        for num, n, px, py, w, h, hole in pads_at(ref, x, y, rot):
            s = rect(px - w, py - h, px + w, py + h)
            cu[F].append((s, n or ''))
            if hole:
                for ly in (IN2, BK):
                    cu[ly].append((s, n or ''))
    cu_list = cu
    crt_tree = STRtree(crt_list)
    cu_tree = {ly: STRtree([s for s, _ in v]) for ly, v in cu.items()}


def blocked(geom, layer, n, clr=CLR):
    # another net's copper on that layer within clr
    if layer not in cu_tree:
        return False
    g = geom.buffer(clr)
    for i in cu_tree[layer].query(g):
        s, other = cu_list[layer][i]
        if other != n and s.intersects(g):
            return True
    return False


def fits(ref, x, y, rot, area=None):
    c = court(ref, x, y, rot)
    if area and (c[0] < area[0] or c[1] < area[1] or c[2] > area[2] or c[3] > area[3]):
        return False
    if c[0] < 0.5 or c[1] < 0.5 or c[2] > 160 - 0.5 or c[3] > 100 - 0.5:
        return False
    g = rect(*c).buffer(GAP - 1e-6)
    if any(crt_list[i].intersects(g) for i in crt_tree.query(g)):
        return False
    for num, n, px, py, w, h, hole in pads_at(ref, x, y, rot):
        s = rect(px - w, py - h, px + w, py + h)
        for ly in ((F, IN2, BK) if hole else (F,)):
            if blocked(s, ly, n or ''):
                return False
        if hole and 'hole' in cu_tree:
            g2 = Point(px, py).buffer(w + 0.25)
            if any(cu_list['hole'][i][0].intersects(g2) for i in cu_tree['hole'].query(g2)):
                return False
    return True


def put(ref, x, y, rot):
    placed[ref] = (x, y, rot)
    c = court(ref, x, y, rot)
    crt_list.append(rect(*c))
    for num, n, px, py, w, h, hole in pads_at(ref, x, y, rot):
        s = rect(px - w, py - h, px + w, py + h)
        for ly in ((F, IN2, BK) if hole else (F,)):
            cu_list.setdefault(ly, []).append((s, n or ''))
        if hole:
            cu_list.setdefault('hole', []).append((Point(px, py).buffer(0.4), ''))
    global crt_tree, cu_tree
    crt_tree = STRtree(crt_list)
    cu_tree = {ly: STRtree([s for s, _ in v]) for ly, v in cu_list.items()}


snap = lambda v: round(round(v / GRID) * GRID, 3)


def put_near(ref, x, y, rot, reach=6.0):
    # ref at (x, y), or the nearest free spot on the grid around it
    best = None
    for dy in np.arange(-reach, reach + 0.01, GRID):
        for dx in np.arange(-reach, reach + 0.01, GRID):
            d = abs(dx) + abs(dy)
            if best and d >= best[0]:
                continue
            if fits(ref, round(x + dx, 3), round(y + dy, 3), rot):
                best = (d, round(x + dx, 3), round(y + dy, 3))
    assert best, 'no room near (%.1f, %.1f) for %s' % (x, y, ref)
    put(ref, best[1], best[2], rot)
    return best[1:]
G = 'GND'
RAILS = ('GND', '+5V', '-5V', 'MASTER_+5VD', '12V')


def by_net(pin, n, refs=None):
    # the new part whose pin carries net n
    hit = [r for r in (refs or new) if pin_net.get((r, pin)) == n]
    assert len(hit) == 1, (pin, n, hit)
    return hit[0]


def pad_xy(ref, num):
    if ref in placed:
        for q in pads_at(ref, *placed[ref]):
            if q[0] == num:
                return q[2], q[3]
    p = [q for q in fps[ref].Pads() if q.GetNumber() == num][0]
    return local(p.GetPosition())


LANE = (13.0, 65.0, 141.0, 98.0)
spilled = []


def spot(ref, area, rots=(0, 180), pitch=GRID, near_ref=None):
    # best free place for a passive inside area: its pads close to the placed pads on its nets
    targets = collections.defaultdict(list)
    for (r, pnum), n in pin_net.items():
        if r == ref or n in RAILS or n.startswith('unconnected') or (r not in placed and r in geo):
            continue
        if any(q[5] == n for q in geo[ref]['pads']):
            if r in placed or r in fps and r not in geo:
                targets[n].append(pad_xy(r, pnum))
    if near_ref:
        cx, cy = placed[near_ref][:2]
    else:
        pts = [p for v in targets.values() for p in v] or [((area[0] + area[2]) / 2, (area[1] + area[3]) / 2)]
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    best = None
    for rot in rots:
        y = area[1]
        while y <= area[3]:
            x = area[0]
            while x <= area[2]:
                cost = 0.05 * (abs(x - cx) + abs(y - cy))
                for num, n, px, py, w, h, hole in pads_at(ref, x, y, rot):
                    if n in targets:
                        cost += min(abs(px - tx) + abs(py - ty) for tx, ty in targets[n])
                if (best is None or cost < best[0]) and fits(ref, x, y, rot, area):
                    best = (cost, x, y, rot)
                x = round(x + pitch, 3)
            y = round(y + pitch, 3)
    if not best and area != LANE:
        # the tile is full: anywhere in the bottom lane, as close as possible
        spilled.append(ref)
        return spot(ref, LANE, rots, pitch, near_ref)
    assert best, 'no room for %s in %s' % (ref, area)
    put(ref, *best[1:])
    return best[1:]


def decap_spot(ref, ic, area):
    # a decoupling cap: as close as possible to the ic pin on its rail
    rail = [q[5] for q in geo[ref]['pads'] if q[5] != G][0]
    pins = [q for q in pads_at(ic, *placed[ic]) if q[1] == rail]
    best = None
    for rot in (0, 90, 180, 270):
        y = area[1]
        while y <= area[3]:
            x = area[0]
            while x <= area[2]:
                pp = [q for q in pads_at(ref, x, y, rot) if q[1] == rail][0]
                cost = min(abs(pp[2] - p[2]) + abs(pp[3] - p[3]) for p in pins)
                if (best is None or cost < best[0]) and fits(ref, x, y, rot, area):
                    best = (cost, x, y, rot)
                x = round(x + GRID, 3)
            y = round(y + GRID, 3)
    if not best and area != LANE:
        spilled.append(ref)
        return decap_spot(ref, ic, LANE)
    assert best, 'no room for %s' % ref
    put(ref, *best[1:])


rebuild()

# ---- 3. placement ----
# meters: an led column per channel near the front edge, its lm3915 beside it with the led outputs facing it, so
# each led lines up with its pin. the dip straddles the +3V3 line on inner 2 at y 85 with the line between pins
DIP_Y = 91.25
MTR = {'L': (17.0, 28.0), 'R': (36.0, 47.0)}           # led column x, dip pin 1 x
labels = []
for ch, (lx, dx) in MTR.items():
    u = by_net('7', 'MTR_%s_REF' % ch, [r for r in new if r.startswith('U')])
    assert fits(u, dx, DIP_Y, 180), (u, court(u, dx, DIP_Y, 180))
    put(u, dx, DIP_Y, 180)
    pin = {q[0]: (q[2], q[3]) for q in pads_at(u, dx, DIP_Y, 180)}
    order = {1: '1', 2: '18', 3: '17', 4: '16', 5: '15', 6: '14', 7: '13', 8: '12', 9: '11', 10: '10'}
    for k in range(1, 11):
        d = by_net('1', 'MTR_%s_%d' % (ch, k), [r for r in new if r.startswith('D')])
        y = pin[order[k]][1] if k > 1 else pin['18'][1] + 2.54
        assert fits(d, lx, y, 180), d
        put(d, lx, y, 180)
    clipled = by_net('2', 'CLIP_%s_A' % ch, [r for r in new if r.startswith('D')])
    yc = snap(pin['10'][1] - 5.0)
    assert fits(clipled, lx, yc, 0), clipled
    put(clipled, lx, yc, 0)
    labels.append((ch, lx, pin['18'][1] + 4.6, 1.0))
    labels.append(('CLIP', lx + 4.2, yc, 0.8))
    # its reference resistor and supply caps on the far side of the dip
    side = (dx + 1.6, pin['9'][1] - 1.0, dx + 5.9, pin['1'][1] + 1.5)
    for r in sorted(r for r in new if HINT.get(r) == u):
        decap_spot(r, u, side)
    spot(by_net('1', 'MTR_%s_REF' % ch), side)
labels.append(('METERS', 22.0, 64.6, 0.8))

# the rest in the bottom lane: tiles left to right in two rows
ROW0 = (55.0, 65.5, 133.0, 80.5)
ROW1 = (55.0, 82.0, 133.0, 97.5)


def tile(ic, x, y, rot, area, parts):
    put_near(ic, x, y, rot)
    for c in sorted(r for r in new if HINT.get(r) == ic):
        decap_spot(c, ic, area)
    for r in parts:
        if r not in placed:
            spot(r, area)


def members(ic):
    # the new passives that share a signal net with ic and with no other new ic more
    sig = lambda r: {q[5] for q in geo[r]['pads'] if q[5] and q[5] not in RAILS}
    ics = [r for r in new if r[0] in 'UK' or r in ('Q980',)]
    out = []
    for r in new:
        if r in ics or r in placed or r[0] not in 'RCDQ':
            continue
        score = {u: len(sig(r) & sig(u)) for u in ics}
        if score.get(ic) and score[ic] == max(score.values()):
            out.append(r)
    return out


# mute relays and their driver, near the output resistors
k_line, k_hp = (by_net('11', n, [r for r in new if r.startswith('K')]) for n in ('LINE_L', 'HP_L'))
put_near(k_line, 60.5, 72.5, 0)
put_near(k_hp, 71.5, 72.5, 0)
q_on = by_net('1', 'MUTE_B', [r for r in new if r.startswith('Q')])
q_ovr = by_net('3', 'MUTE_B', [r for r in new if r.startswith('Q')])
mute_parts = [r for r in new if r not in placed and r[0] in 'RCDQ' and r != q_on and r not in HINT
              and any(q[5] and 'MUTE' in q[5] for q in geo[r]['pads'])]
tile(q_on, 82.0, 72.0, 0, (78.0, 65.5, 96.5, 80.5), mute_parts)
# mono switch and its summing amp
u_sw = by_net('11', 'MONO_SEL_N', [r for r in new if r.startswith('U')])
u_sum = [r for r in new if comps[r][0] == 'OPA1678' and any(q[5] == 'MONO_SUM' for q in geo[r]['pads'])][0]
mono_parts = [r for r in new if r not in placed and r[0] in 'RCQ' and r not in HINT
              and any(q[5] and 'MONO' in q[5] for q in geo[r]['pads'])]
summing = [r for r in mono_parts if any(q[5] and re.search('MONO_(SUMN|INV|N2)$', q[5]) for q in geo[r]['pads'])]
tile(u_sum, 103.0, 72.0, 0, (97.5, 65.5, 113.5, 80.5), summing)
tile(u_sw, 119.0, 72.0, 0, (114.0, 65.5, 133.0, 80.5), [r for r in mono_parts if r not in placed])
# peak detectors, clip comparators (left and right identical), thresholds
u_pk = [r for r in new if comps[r][0] == 'OPA1678' and any(q[5] == 'PK_L_HOLD' for q in geo[r]['pads'])][0]
pk_parts = [r for r in new if r not in placed and r[0] in 'RCD' and r not in HINT
            and any(q[5] and q[5].startswith('PK_') for q in geo[r]['pads'])]
tile(u_pk, 61.0, 89.5, 0, (55.0, 82.0, 70.0, 97.5), pk_parts)
cl = {}
for ch, x in (('L', 76.5), ('R', 92.5)):
    u = by_net('1', 'CLIP_%s_OC' % ch, [r for r in new if r.startswith('U')])
    parts = [r for r in new if r not in placed and r[0] in 'RCQ' and r not in HINT
             and any(q[5] and q[5].startswith('CLIP_%s_' % ch) for q in geo[r]['pads'])]
    cl[ch] = (u, x, parts)
# left first, then right as a copy of it where the parts pair up
u, x, parts = cl['L']
tile(u, x, 89.5, 0, (71.0, 82.0, 86.5, 97.5), parts)
ur, xr, parts_r = cl['R']
shift = xr - x
put_near(ur, placed[u][0] + shift, placed[u][1], 0, 0.0)


def lr(n):
    n = (n or '').replace('_L_', '_R_')
    return n[:-2] + '_R' if n.endswith('_L') else n


pair = {}
for r in parts + sorted(c for c in new if HINT.get(c) == u):
    want = sorted(((q[0], lr(q[5])) for q in geo[r]['pads']))
    pool = parts_r + sorted(c for c in new if HINT.get(c) == ur)
    hit = [s for s in pool if s not in pair.values() and comps[s] == comps[r] and
           sorted(((q[0], q[5] or '') for q in geo[s]['pads'])) == want]
    if hit:
        pair[r] = hit[0]
copied = 0
for r, s in pair.items():
    x, y, rot = placed[r]
    if fits(s, x + shift, y, rot):
        put(s, x + shift, y, rot)
        copied += 1
for s in parts_r + sorted(c for c in new if HINT.get(c) == ur):
    if s not in placed:
        spot(s, (87.0, 82.0, 102.5, 97.5))
th = [r for r in new if r not in placed and r[0] in 'RC' and any(q[5] in ('CLIP_TH_P', 'CLIP_TH_N') for q in geo[r]['pads'])]
for r in th:
    spot(r, (103.0, 82.0, 118.0, 97.5))
# digital +5V ferrite and its caps beside the backplane connector's +5V pins
fb = by_net('1', 'MASTER_5V_BP_IN', [r for r in new if r.startswith('FB')])
put_near(fb, 138.0, 84.5, 90)
for r in [r for r in new if r not in placed and r.startswith('C') and {q[5] for q in geo[r]['pads']} == {G, 'MASTER_+5VD'}]:
    spot(r, (132.0, 70.0, 140.8, 89.0))
left = [r for r in new if r not in placed]
for r in left:
    spot(r, (55.0, 65.5, 133.0, 97.5))
print('parts that did not fit their tile: %s' % ' '.join(spilled))
print('placed %d new parts; right clip tile copied from the left one for %d of %d parts' % (len(placed), copied, len(pair)))

for ref, (x, y, rot) in placed.items():
    f = fps[ref]
    f.SetOrientationDegrees(rot)
    f.SetPosition(V(x, y))
    t = f.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(int(0.8 * MM), int(0.8 * MM)))
    t.SetTextThickness(int(0.12 * MM))
    c = court(ref, x, y, rot)
    t.SetPosition(V((c[0] + c[2]) / 2, c[1] - 0.7))
    t.SetTextAngleDegrees(0)
    # ics, transistors, relays and connectors show their reference; passives and leds do not, as on the rest
    t.SetVisible(ref[0] in 'UQK' or ref.startswith('J'))

# ---- 4. scripted copper ----
lay = []


def track(n, a, z, w=W_SIG, layer=F):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(*a))
    t.SetEnd(V(*z))
    t.SetWidth(int(w * MM))
    t.SetLayer(layer)
    t.SetNet(net(n))
    b.Add(t)
    lay.append(t)


def via(n, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y))
    v.SetWidth(F, int(VIA_D * MM))
    v.SetDrill(int(VIA_HOLE * MM))
    v.SetNet(net(n))
    b.Add(v)
    lay.append(v)


# meter leds: each cathode straight across to its pin, the anodes on one 0.4 mm line down the column
for ch, (lx, dx) in MTR.items():
    u = [r for r in placed if r.startswith('U') and pin_net.get((r, '7')) == 'MTR_%s_REF' % ch][0]
    pin = {q[0]: (q[2], q[3]) for q in pads_at(u, *placed[u])}
    order = {2: '18', 3: '17', 4: '16', 5: '15', 6: '14', 7: '13', 8: '12', 9: '11', 10: '10'}
    anodes = []
    for k in range(1, 11):
        d = by_net('1', 'MTR_%s_%d' % (ch, k), [r for r in new if r.startswith('D')])
        p = {q[0]: (q[2], q[3]) for q in pads_at(d, *placed[d])}
        n = 'MTR_%s_%d' % (ch, k)
        if k == 1:
            # pin 1 is on the far row: down past the dip's end, then across
            a, z = pin['1'], p['1']
            track(n, a, (a[0], z[1]))
            track(n, (a[0], z[1]), z)
        else:
            track(n, p['1'], pin[order[k]])
        anodes.append(p['2'])
    anodes.sort(key=lambda q: q[1])
    track('MASTER_+5VD', anodes[0], anodes[-1], W_PWR)


# J7 pin 6 (MONO) sits between pins whose stubs and vias leave no gap: it leaves from the inner end of its pad,
# runs down past the other pins to clear the connector and drops to the inner layers, where the router takes over
p6 = [q for q in fps['J7'].Pads() if q.GetNumber() == '6'][0]
px, py = local(p6.GetPosition())
sz = p6.GetBoundingBox()
inner = local(sz.GetOrigin())[0] - 0.35
low = max(local(q.GetPosition())[1] for q in fps['J7'].Pads() if q.GetNumber().isdigit()) + 3.35
track('MONO_FFC', (px, py), (inner + 0.2, py))
track('MONO_FFC', (inner + 0.2, py), (inner, py + 0.2))
track('MONO_FFC', (inner, py + 0.2), (inner, low))
track('MONO_FFC', (inner, low), (inner + 3.65, low))
via('MONO_FFC', inner + 3.65, low)


rebuild()


# ground: every new surface-mount ground pad gets a via onto the planes, at the nearest free place
def free_via(x, y, n):
    g = Point(x, y).buffer(VIA_D / 2)
    for ly in (F, IN2, BK):
        if blocked(g, ly, n):
            return False
    h = Point(x, y).buffer(VIA_HOLE / 2 + 0.25)
    if 'hole' in cu_tree and any(cu_list['hole'][i][0].intersects(h) for i in cu_tree['hole'].query(h)):
        return False
    return True


def add_cu(geom, layer, n):
    cu_list.setdefault(layer, []).append((geom, n))
    cu_tree[layer] = STRtree([s for s, _ in cu_list[layer]])


gvias = 0
for ref in sorted(placed):
    for num, n, px, py, w, h, hole in pads_at(ref, *placed[ref]):
        if n != G or hole:
            continue
        best = None
        for dx in np.arange(-2.0, 2.01, 0.25):
            for dy in np.arange(-2.0, 2.01, 0.25):
                x, y = round(px + dx, 3), round(py + dy, 3)
                d = abs(dx) + abs(dy)
                if best and d >= best[0]:
                    continue
                # straight or 45 degree stubs only
                if dx and dy and abs(abs(dx) - abs(dy)) > 1e-6:
                    continue
                if not free_via(x, y, G):
                    continue
                stub = LineString([(px, py), (x, y)]).buffer(W_SIG / 2) if d else None
                if stub is not None and blocked(stub, F, G):
                    continue
                best = (d, x, y)
        if best:
            _, x, y = best
            via(G, x, y)
            if best[0]:
                track(G, (px, py), (x, y))
            g = Point(x, y).buffer(VIA_D / 2)
            for ly in (F, IN2, BK):
                add_cu(g, ly, G)
            add_cu(Point(x, y).buffer(VIA_HOLE / 2), 'hole', '')
            gvias += 1

# ---- 5. labelled silkscreen blocks, as on the fx card ----


def silk(text, x, y, size=0.8, left=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(int(size * MM), int(size * MM)))
    t.SetTextThickness(int(0.15 * size * MM))
    if left:
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetPosition(V(x, y))
    b.Add(t)


for text, x, y, size in labels:
    silk(text, x, y, size)
RAIL = lambda n: n == '' or 'GND' in n or '5V' in n or '12V' in n or n.startswith('unconnected')
pn = {r: {p.GetNetname() for p in f.Pads()} for r, f in fps.items()}
ics = [r for r in NAME if r in fps]
mem = collections.defaultdict(list)
for r, f in fps.items():
    if r in ics or (r[0] not in 'RCQDL' and not r.startswith('FB')) or f.GetPosition().y / MM > FX_Y:
        continue
    if comps.get(r, ('',))[0] in ('GREEN', 'YELLOW', 'RED'):
        continue
    sig = {n for n in pn[r] if not RAIL(n)}
    best = max(ics, key=lambda u: (len(sig & pn[u]), -abs(fps[u].GetPosition().x - f.GetPosition().x)
                                   - abs(fps[u].GetPosition().y - f.GetPosition().y)))
    d = abs(fps[best].GetPosition().x - f.GetPosition().x) + abs(fps[best].GetPosition().y - f.GetPosition().y)
    if (sig & pn[best] or all(RAIL(n) for n in pn[r])) and d < 12 * MM:
        mem[best].append(r)


def crt(f):
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    r = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    (x0, y0), (x1, y1) = local(r.GetOrigin()), local(r.GetEnd())
    return x0, y0, x1, y1


def blk(u):
    q = [crt(fps[u])] + [crt(fps[r]) for r in mem[u]]
    return (min(v[0] for v in q) - 0.3, min(v[1] for v in q) - 0.3, max(v[2] for v in q) + 0.3, max(v[3] for v in q) + 0.3)


hit = lambda a, z: not (a[2] <= z[0] or z[2] <= a[0] or a[3] <= z[1] or z[3] <= a[1])
dist = lambda u, r: abs(fps[u].GetPosition().x - fps[r].GetPosition().x) + abs(fps[u].GetPosition().y - fps[r].GetPosition().y)
for _ in range(400):
    bx = {u: blk(u) for u in ics}
    pr = next(((u, v) for i, u in enumerate(ics) for v in ics[i + 1:] if hit(bx[u], bx[v])), None)
    if not pr:
        break
    cand = [(dist(u, r), u, r) for u in pr for r in mem[u]]
    if not cand:
        break
    _, u, r = max(cand)
    mem[u].remove(r)
for u in ics:
    x0, y0, x1, y1 = blk(u)
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(V(x0, y0))
    s.SetEnd(V(x1, y1))
    s.SetLayer(pcbnew.F_SilkS)
    s.SetWidth(int(0.12 * MM))
    b.Add(s)
    silk(NAME[u], x0 + 0.2, y0 - 0.7, 0.8, True)
b.Save(DST)

# the nets the router has to finish: every net on a new part or a changed pad, except ground (planes and vias)
todo = sorted({pin_net[(r, q[0])] for r in placed for q in geo[r]['pads'] if (r, q[0]) in pin_net}
              | {c[3] for c in changed} | {c[2] for c in changed if c[2] in nets})
todo = [n for n in todo if n != G and not n.startswith('unconnected') and len(nets.get(n, ())) > 1]
json.dump(todo, open(DST + '.nets.json', 'w'))
print('pads with a new net: %s' % ', '.join('%s.%s %s -> %s' % c[:4] for c in changed))
print('copper removed: %s' % {n: dict(collections.Counter(k for k in v)) for n, v in removed.items()})
print('new parts %d, scripted items %d, ground vias %d, nets for the router %d' % (len(new), len(lay), gvias, len(todo)))
