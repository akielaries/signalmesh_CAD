import math
import os
import re
import shutil
import subprocess
import sys

import pcbnew

# per-net smoothing: nets routed in a crowd take detours and jogs. each signal net is ripped and routed alone
# with everything else fixed (reroute.py, 3d router); the new route is kept only if the net is still
# complete and the route is clearly better (fewer vias, or shorter, or far fewer segments without getting
# longer), otherwise the board is restored. ddr3, vita la, transceiver / usb / ethernet pairs and power are
# skipped (length rules or wide copper). usage: smooth.py <board> [net regex]
PCB = sys.argv[1]
PAT = re.compile(sys.argv[2]) if len(sys.argv) > 2 else re.compile('.')
HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
SKIP = re.compile(r'^(\+|-|GND|VTT|VADJ|VCC|VREF|/POWER/|DDR_|/DDR3/|MEZZ_|GTP|/FPGA_GTP|SFP\d_(TD|RD)|USB|ETH_(TX|RX)[PN]|/MCU_IO/ETH_(TX|RX)[PN]|ETH_AVDD|unconnected)')
LOG = open(PCB + '.smooth.log', 'a')


def metrics(b, net):
    ts = b.Tracks()
    segs = [ts[i] for i in range(len(ts)) if ts[i].GetNetname() == net and ts[i].GetClass() == 'PCB_TRACK']
    nv = sum(1 for i in range(len(ts)) if ts[i].GetNetname() == net and ts[i].GetClass() == 'PCB_VIA')
    return sum(t.GetLength() for t in segs) / 1e6, nv, len(segs)


def unconnected(b):
    # kicad's total unconnected count after a zone refill; only one net changes per step, so the net is
    # still complete exactly when this does not rise
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.BuildConnectivity()
    return b.GetConnectivity().GetUnconnectedCount(False)


def say(s):
    print(s, flush=True)
    LOG.write(s + '\n')
    LOG.flush()


b = pcbnew.LoadBoard(PCB)
u_now = unconnected(b)
ts = b.Tracks()
cand = {}
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if n and not SKIP.search(n) and PAT.search(n) and not t.IsLocked():
        cand[n] = 1
nets = []
for n in sorted(cand):
    L, v, s = metrics(b, n)
    nets.append((v * 3 + s / 10.0, n))
nets.sort(reverse=True)    # worst-looking nets first
say('smoothing %d signal nets (%d unconnected now)' % (len(nets), u_now))
kept = 0
snap = PCB + '.smooth.snap'
for _, n in nets:
    b0 = pcbnew.LoadBoard(PCB)
    L0, v0, s0 = metrics(b0, n)
    shutil.copy(PCB, snap)
    env = dict(os.environ, R3D='1', FLAT_COST='1', VIA_COST='3', NEG_ITERS='12', MARGIN='5', WIDTH='0.127', CLR='0.127')
    subprocess.run([PY, '-u', os.path.join(HERE, 'reroute.py'), PCB, 'rip', n], env=env, cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([PY, '-u', os.path.join(HERE, 'reroute.py'), PCB, 'route', n], env=env, cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    b1 = pcbnew.LoadBoard(PCB)
    u1 = unconnected(b1)
    ok = u1 <= u_now
    L1, v1, s1 = metrics(b1, n)
    better = u1 < u_now or ok and (v1 < v0 and L1 <= L0 * 1.15 or L1 < L0 * 0.85 and v1 <= v0 or s1 < s0 * 0.6 and L1 <= L0 and v1 <= v0)
    if better:
        kept += 1
        u_now = u1
        say('%-22s kept: %.1f mm / %d vias / %d segs -> %.1f / %d / %d' % (n, L0, v0, s0, L1, v1, s1))
    else:
        shutil.copy(snap, PCB)
        say('%-22s restored (%s: %.1f / %d / %d)' % (n, 'better route not found' if ok else 'net broke', L1, v1, s1))
say('smooth: %d of %d nets improved' % (kept, len(nets)))
