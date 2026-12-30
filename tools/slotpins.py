#!/usr/bin/env python3
# slot connector pinout from docs/slot_pins.csv: an isometric picture of the DIN 41612 connector with
# every pin coloured by function, and the pin table inside docs/slot.md (between the two markers)
#
# usage:
#   tools/slotpins.py            write docs/export/slot_pinout.svg (isometric overview) and slot_pinmap.svg
#                                (flat map: every pin tile carries its key code, pin and net) and refresh the
#                                table in docs/slot.md

import csv
import html
import math
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, 'docs', 'slot_pins.csv')
SVG = os.path.join(REPO, 'docs', 'export', 'slot_pinout.svg')
MAP = os.path.join(REPO, 'docs', 'export', 'slot_pinmap.svg')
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
# short key printed on every tile of the flat map, so a pin's function reads without the colour
KEY = {'vbus': 'VIN', 'p5': '5V', 'gnd': 'GND', 'eth': 'ETH', 'can': 'CAN', 'rs485': '485', 'i2c': 'I2C', 'sync': 'SYN',
       'link': 'LNK', 'ctrl': 'CTL', 'addr': 'ADR', 'tdm': 'TDM', 'trig': 'TRG', 'uart': 'UART', 'spi': 'SPI',
       'jtag': 'JTG', 'aux': 'AUX', 'pres': 'PRS', 'c2c': 'C2C', 'proposed': 'NEW', 'spare': ''}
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


def build_map(rows):
    # flat map: position runs down the page, rows a b c across, one readable tile per pin
    pins = {r['pin']: r for r in rows}
    used = [k for k, _, _ in GROUPS if any(r['group'] == k for r in rows)]
    cnt = {k: sum(1 for r in rows if r['group'] == k) for k in used}
    TW, TH, GX, GY = 236, 24, 8, 4
    X0, Y0 = 64, 96
    out = []
    for ci, row in enumerate('abc'):
        x = X0 + ci * (TW + GX)
        out.append('<text x="%d" y="%d" class="hd" text-anchor="middle">row %s</text>' % (x + TW / 2, Y0 - 12, row))
    for i in range(32):
        y = Y0 + i * (TH + GY)
        out.append('<text x="%d" y="%d" class="pos" text-anchor="end">%d</text>' % (X0 - 12, y + 17, i + 1))
        for ci, row in enumerate('abc'):
            p = pins['%s%d' % (row, i + 1)]
            x = X0 + ci * (TW + GX)
            c = COL[p['group']]
            free = p['status'] == 'spare'
            dash = ' stroke-dasharray="3,2"' if p['status'] == 'proposed' else ''
            tip = '%s  %s' % (p['pin'], p['name'] or 'free')
            if p['note']:
                tip += '  -  ' + p['note']
            g = ['<g><title>%s</title>' % html.escape(tip)]
            g.append('<rect x="%d" y="%d" width="%d" height="%d" rx="4" fill="%s" stroke="%s" stroke-width="1"%s/>'
                     % (x, y, TW, TH, '#fafbfc' if free else '#ffffff', '#d5d9df' if free else '#aab1bb', dash))
            if not free:
                # colour chip with the key beside it; a notch marks nets that are separate on every slot
                g.append('<rect x="%d" y="%d" width="12" height="%d" rx="3" fill="%s"/>' % (x + 4, y + 4, TH - 8, c))
                g.append('<text x="%d" y="%d" class="key">%s</text>' % (x + 21, y + 16, KEY[p['group']]))
                g.append('<text x="%d" y="%d" class="net">%s</text>' % (x + 62, y + 16.5, html.escape(p['name'])))
                if p['scope'] == 'slot':
                    g.append('<circle cx="%d" cy="%d" r="3.2" fill="none" stroke="#20242a" stroke-width="1.3"/>' % (x + TW - 12, y + TH / 2))
            else:
                g.append('<text x="%d" y="%d" class="free">free</text>' % (x + 62, y + 16.5))
            g.append('</g>')
            out.append(''.join(g))
    # legend: key, colour, meaning, pin count
    lx, ly = X0 + 3 * (TW + GX) + 28, Y0
    out.append('<text x="%d" y="%d" class="hd">key</text>' % (lx, ly - 12))
    for k, key in enumerate(used):
        name = [n for kk, n, _ in GROUPS if kk == key][0]
        y = ly + k * 26
        out.append('<rect x="%d" y="%d" width="12" height="16" rx="3" fill="%s"/>' % (lx, y, COL[key]))
        out.append('<text x="%d" y="%d" class="key">%s</text>' % (lx + 18, y + 12.5, KEY[key] or '-'))
        out.append('<text x="%d" y="%d" class="leg">%s</text>' % (lx + 60, y + 12.5, html.escape(name)))
        out.append('<text x="%d" y="%d" class="cnt" text-anchor="end">%d</text>' % (lx + 262, y + 12.5, cnt[key]))
    y = ly + len(used) * 26 + 14
    out.append('<circle cx="%d" cy="%d" r="3.2" fill="none" stroke="#20242a" stroke-width="1.3"/>' % (lx + 6, y + 4))
    out.append('<text x="%d" y="%d" class="leg">own net on every slot (not bussed)</text>' % (lx + 18, y + 8))
    out.append('<rect x="%d" y="%d" width="12" height="12" rx="3" fill="#ffffff" stroke="#aab1bb" stroke-dasharray="3,2"/>' % (lx, y + 20))
    out.append('<text x="%d" y="%d" class="leg">proposed, not wired yet</text>' % (lx + 18, y + 30))
    out.append('<text x="%d" y="40" class="ttl">slot pin map, DIN 41612 type C, 3 x 32</text>' % X0)
    out.append('<text x="%d" y="60" class="leg">each tile: colour and key = function, then the net name; position 1 is at the top</text>' % X0)
    w, hh = lx + 290, Y0 + 32 * (TH + GY) + 24
    head = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="system-ui, sans-serif">'
            '<style>.hd{font-size:13px;font-weight:600;fill:#20242a}.pos{font-size:12px;fill:#5a626d;font-variant-numeric:tabular-nums}'
            '.key{font-size:10.5px;font-weight:700;fill:#444b55;letter-spacing:.4px}'
            '.net{font-size:12.5px;fill:#14171b;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}'
            '.free{font-size:12px;fill:#9aa1ab;font-style:italic}.leg{font-size:12.5px;fill:#20242a}'
            '.cnt{font-size:12px;fill:#5a626d;font-variant-numeric:tabular-nums}.ttl{font-size:17px;font-weight:600;fill:#20242a}</style>'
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
    open(MAP, 'w', encoding='utf-8').write(build_map(rows))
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
