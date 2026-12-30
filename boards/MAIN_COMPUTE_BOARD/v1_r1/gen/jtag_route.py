import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0] if '/' in __file__ else '.')
from rt import RT
# jtag: In5 south out of the fpga, east below the fmc band to four staggered vias, then front lanes between the
# SW3 pads down to the header pins; via order puts tdi and tms in header order so nothing crosses
r = RT(sys.argv[1]); F, I5 = 'F.Cu', 'In5.Cu'
def lane(net, via, xi, ys, xo, yt, xv, tail):
    d = 0.4 if abs(xi - via[0]) < 0.5 else 0.6
    r.path(net, I5, 0.1, [via, (xi, via[1] + d), (xi, ys), (xo, ys + (xi - xo)), (xo, 104.5)], 0.09)
    r.path(net, I5, 0.127, [(xo, 104.5), (xo, yt - 0.3), (xo + 0.3, yt), (xv, yt)], 0.127)
    r.via(net, xv, yt, 0.45, 0.2, 0.127)
    r.path(net, F, 0.127, [(xv, yt)] + tail, 0.127)
lane('FPGA_TDI', (124.0, 96.0), 124.6, 103.7, 123.88, 110.05, 128.0, [(128.0, 125.0), (127.16, 125.84), (127.16, 128.4)])
lane('FPGA_TMS', (124.0, 97.0), 124.4, 103.5, 123.62, 111.2, 128.45, [(128.45, 123.6), (129.7, 124.85), (129.7, 128.4)])
lane('FPGA_TDO', (124.0, 98.0), 123.6, 104.0, 123.36, 111.65, 127.55, [(127.55, 123.8), (124.62, 126.73), (124.62, 128.4)])
lane('FPGA_TCK', (123.0, 99.0), 123.4, 103.8, 123.1, 112.1, 127.1, [(127.1, 121.0), (122.08, 126.02), (122.08, 128.4)])
print('complaints', len(r.bad)); print('\n'.join(r.bad[:40]))
if len(sys.argv) > 2: r.save(sys.argv[2])
