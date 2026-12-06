import math
import sys

import pcbnew

# clear the low-speed stragglers out of the stm32 <-> fpga corridor so In2 / In5 are open lanes for the
# hand-routed bus: signal nets lose all routing except bga dogbones; the listed power nets lose only the
# pieces inside the corridor. usage: corrstrip.py <board>
PCB = sys.argv[1]
MM = 1e6
FAN = 0.95
X0, Y0, X1, Y1 = 134.5, 82.0, 150.0, 108.0
SIGNALS = {'SC_SWDIO', 'SC_SWO', 'SC_SWCLK', 'SC_NRST', 'BP_TDM_MCLK', 'BP_TDM_FS', 'VADJ_SEL1', 'AUD_CLK_44K',
           'AUD_DAC_SCLK', 'USBH_VBUS_EN', 'STM32_DAC1_OUT1', 'FPGA_M2'}
POWER = {'+3V3_AUD', '+3V3_VDDA'}
b = pcbnew.LoadBoard(PCB)
balls = {}
for ref in ('U11', 'U100'):
    f = b.FindFootprintByReference(ref)
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        balls.setdefault(p.GetNetname(), []).append((p.GetPosition().x / MM, p.GetPosition().y / MM))
near = lambda n, x, y: any(math.hypot(x - bx, y - by) <= FAN for bx, by in balls.get(n, ()))
inside = lambda x, y: X0 < x < X1 and Y0 < y < Y1
ts = b.Tracks()
kill = []
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if t.GetClass() == 'PCB_VIA':
        x, y = t.GetPosition().x / MM, t.GetPosition().y / MM
        if (n in SIGNALS and not near(n, x, y)) or (n in POWER and inside(x, y)):
            kill.append(t)
        continue
    a = (t.GetStart().x / MM, t.GetStart().y / MM)
    z = (t.GetEnd().x / MM, t.GetEnd().y / MM)
    if n in SIGNALS and not (near(n, *a) and near(n, *z)):
        kill.append(t)
    elif n in POWER and inside((a[0] + z[0]) / 2, (a[1] + z[1]) / 2):
        kill.append(t)
for t in kill:
    b.Remove(t)
GRAVE = kill
b.Save(PCB)
print('corridor stragglers cleared: %d items (%s)' % (len(kill), ', '.join(sorted({t.GetNetname() for t in kill}))))
