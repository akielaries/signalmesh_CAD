#!/usr/bin/env python3
# slot connector pinout from docs/slot_pins.csv: an isometric picture of the DIN 41612 connector with
# every pin coloured by function, and the pin table inside docs/slot.md (between the two markers)
#
# usage:
#   tools/slotpins.py            write docs/export/slot_pinout.svg and refresh the table in docs/slot.md

import csv
import html
import math
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, 'docs', 'slot_pins.csv')
SVG = os.path.join(REPO, 'docs', 'export', 'slot_pinout.svg')
MD = os.path.join(REPO, 'docs', 'slot.md')

GROUPS = [
    ('vbus', 'bus voltage (VIN)', '#d1495b'), ('p5', '+5V', '#f08a24'), ('gnd', 'ground', '#4a4e57'),
    ('eth', 'Ethernet 10/100', '#2e86ab'), ('can', 'CAN', '#3fa34d'), ('rs485', 'RS-485', '#8cb369'),
    ('i2c', 'I2C', '#7b5ea7'), ('sync', 'sync clock and pulse', '#e0b000'), ('link', 'link lines', '#00a6a6'),
    ('ctrl', 'reset, alert', '#c2528b'), ('addr', 'slot address', '#9c6644'),
    ('tdm', 'TDM audio', '#ff8fab'), ('trig', 'triggers', '#b5179e'), ('uart', 'console UART', '#577590'),
    ('spi', 'service SPI', '#90be6d'), ('jtag', 'JTAG and daisy chain', '#f9c74f'), ('aux', 'VNEG, 3V3 aux', '#a44a3f'),
    ('pres', 'card present', '#4cc9f0'), ('c2c', 'C2C ring (FPGA link)', '#f72585'),
    ('proposed', 'proposed, not wired', '#cfe3ff'), ('spare', 'free', '#e9ecef'),
]
COL = {k: c for k, _, c in GROUPS}
PX = 30.0          # pixels per 2.54 mm pin pitch
C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))
OX, OY = 150.0, 170.0


def iso(x, y, z=0.0):
    # x along the 32 positions, y across the three rows, z up
    return OX + (x - y) * C30 * PX, OY + (x + y) * S30 * PX - z * PX


def poly(pts, fill, stroke='#20242a', sw=0.8, extra=''):
    d = ' '.join('%.1f,%.1f' % p for p in pts)
    return '<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s"%s/>' % (d, fill, stroke, sw, extra)


def shade(c, f):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(v * f))) for v in (r, g, b))


def build_svg(rows):
    pins = {r['pin']: r for r in rows}
    out = []
    # body: 32 positions long, 3 rows deep, with a margin and some height
    x0, x1, y0, y1, h = -0.9, 31.9, -0.8, 2.8, 0.9
    top = [iso(x0, y0, h), iso(x1, y0, h), iso(x1, y1, h), iso(x0, y1, h)]
    out.append(poly([iso(x0, y1, h), iso(x1, y1, h), iso(x1, y1, 0), iso(x0, y1, 0)], '#b9bec7'))
    out.append(poly([iso(x1, y0, h), iso(x1, y1, h), iso(x1, y1, 0), iso(x1, y0, 0)], '#a3a9b3'))
    out.append(poly(top, '#d4d8de'))
    # pins as short posts, back row first so the front ones overlap correctly
    s, ph = 0.30, 0.45
    for ri, row in enumerate('cba'):
        y = 2 - ri if False else {'a': 2, 'b': 1, 'c': 0}[row]
        for i in range(32):
            p = pins['%s%d' % (row, i + 1)]
            c = COL[p['group']]
            dash = ' stroke-dasharray="2.2,1.6"' if p['status'] == 'proposed' else ''
            tip = '%s  %s' % (p['pin'], p['name'] or 'free')
            if p['status'] == 'proposed':
                tip += '  (proposed)'
            if p['note']:
                tip += '  -  ' + p['note']
            g = ['<g><title>%s</title>' % html.escape(tip)]
            z0, z1 = h, h + ph
            g.append(poly([iso(i - s, y + s, z1), iso(i + s, y + s, z1), iso(i + s, y + s, z0), iso(i - s, y + s, z0)], shade(c, 0.78), extra=dash))
            g.append(poly([iso(i + s, y - s, z1), iso(i + s, y + s, z1), iso(i + s, y + s, z0), iso(i + s, y - s, z0)], shade(c, 0.62), extra=dash))
            g.append(poly([iso(i - s, y - s, z1), iso(i + s, y - s, z1), iso(i + s, y + s, z1), iso(i - s, y + s, z1)], c, extra=dash))
            g.append('</g>')
            out.append(''.join(g))
    # row letters at the left end, position numbers along the front edge
    for row, y in (('a', 2), ('b', 1), ('c', 0)):
        x, yy = iso(-1.7, y, h)
        out.append('<text x="%.1f" y="%.1f" class="lab" text-anchor="middle">%s</text>' % (x, yy + 4, row))
    for i in (1, 5, 10, 15, 20, 25, 30, 32):
        x, yy = iso(i - 1, 3.9, 0)
        out.append('<text x="%.1f" y="%.1f" class="num" text-anchor="middle">%d</text>' % (x, yy + 4, i))
    # legend
    lx, ly = 640.0, 30.0
    for k, (key, name, c) in enumerate(GROUPS):
        cx, cy = lx + (k % 2) * 210, ly + (k // 2) * 22
        dash = ' stroke-dasharray="2.2,1.6"' if key == 'proposed' else ''
        out.append('<rect x="%.0f" y="%.0f" width="14" height="14" fill="%s" stroke="#20242a" stroke-width="0.8"%s/>' % (cx, cy, c, dash))
        out.append('<text x="%.0f" y="%.0f" class="leg">%s</text>' % (cx + 20, cy + 11, html.escape(name)))
    out.append('<text x="40" y="44" class="ttl">slot connector, DIN 41612 type C, 3 x 32</text>')
    out.append('<text x="40" y="64" class="leg">seen from the card side of the backplane socket; hover a pin for its name</text>')
    w, hh = 1190, 830
    head = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="system-ui, sans-serif">'
            '<style>.lab{font-size:15px;font-weight:600;fill:#20242a}.num{font-size:12px;fill:#444b55}'
            '.leg{font-size:12.5px;fill:#20242a}.ttl{font-size:17px;font-weight:600;fill:#20242a}</style>'
            '<rect width="100%%" height="100%%" fill="#ffffff"/>' % (w, hh, w, hh))
    return head + '\n'.join(out) + '</svg>\n'


def build_table(rows):
    pins = {r['pin']: r for r in rows}

    def cell(p):
        r = pins[p]
        if r['status'] == 'spare':
            return ''
        return '*%s*' % r['name'] if r['status'] == 'proposed' else '`%s`' % r['name']
    t = ['| pos | row a | row b | row c |', '|---|---|---|---|']
    for i in range(1, 33):
        t.append('| %d | %s | %s | %s |' % (i, cell('a%d' % i), cell('b%d' % i), cell('c%d' % i)))
    return '\n'.join(t)


def main():
    rows = list(csv.DictReader(open(SRC, encoding='utf-8')))
    os.makedirs(os.path.dirname(SVG), exist_ok=True)
    open(SVG, 'w', encoding='utf-8').write(build_svg(rows))
    if os.path.exists(MD):
        s = open(MD, encoding='utf-8').read()
        a, b = '<!-- pins:begin -->', '<!-- pins:end -->'
        if a in s and b in s:
            s = s[:s.index(a) + len(a)] + '\n' + build_table(rows) + '\n' + s[s.index(b):]
            open(MD, 'w', encoding='utf-8').write(s)
    n = {k: sum(1 for r in rows if r['status'] == k) for k in ('fitted', 'proposed', 'spare')}
    print('slotpins: %d pins (%s) -> %s' % (len(rows), ', '.join('%d %s' % (v, k) for k, v in n.items()), os.path.relpath(SVG, REPO)))


if __name__ == '__main__':
    main()
