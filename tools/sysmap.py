#!/usr/bin/env python3
import os

# system picture for docs/index.md: the backplane with its six slots, the cards in them, the panels cabled
# to the cards and what runs along the backplane. plain svg, no script. usage: tools/sysmap.py
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SVG = os.path.join(REPO, 'docs', 'export', 'system.svg')
W, H = 1110, 700
INK, SOFT, LINE = '#20242a', '#5b6470', '#9aa3ae'
SX, SW, SP = 250, 116, 134          # first slot x, card width, slot pitch
CARDS = [('MAIN_COMPUTE', ['STM32H755', 'Artix-7 100T', 'DDR3L, Ethernet', 'USB, SFP, audio'], '#dbe7fb', '#3b6fd4'),
         ('AUDIO MASTER', ['front end', 'drive, tremolo', 'outputs'], '#fbe6d4', '#d4783b'),
         ('AUDIO FX', ['filter, chorus', 'delay, reverb'], '#fbe6d4', '#d4783b'),
         None, None, None]
PANELS = [(0, 0, 'OSC_CTRL', 'scope panel'), (1, 2, 'AUDIO_CTRL', 'audio panel: pots for both cards')]
BUSES = [('#d43b3b', 'bus voltage 9-24 V, own shunt and monitor per slot; +5V'),
         ('#3b9d5b', 'I2C, CAN, RS-485, reset, alert, slot address'),
         ('#3b6fd4', 'Ethernet 10/100: one switch port per slot'),
         ('#b5179e', 'sync clock 24.576 MHz: one buffered line per slot'),
         ('#8a6d1d', 'TDM audio, triggers, links, UART, SPI, JTAG chain'),
         ('#4c9fb0', 'chip select and card present: one line per slot, I2C expander')]


def rect(x, y, w, h, fill, stroke, extra=''):
    return '<rect x="%d" y="%d" width="%d" height="%d" rx="5" fill="%s" stroke="%s" stroke-width="1.4"%s/>' % (x, y, w, h, fill, stroke, extra)


def text(x, y, s, cls='t', anchor='middle'):
    return '<text x="%d" y="%d" class="%s" text-anchor="%s">%s</text>' % (x, y, cls, anchor, s)


def main():
    o = []
    # level names down the left side
    for y, name, sub in ((58, 'panels', 'cabled to a card'), (210, 'cards', 'plug into a slot'),
                         (364, 'slot standard', 'one pinout, 96 pins'), (470, 'backplane', 'power, buses, switch')):
        o.append(text(22, y, name, 'lvl', 'start'))
        o.append(text(22, y + 17, sub, 's', 'start'))
    for y in (112, 330, 398):
        o.append('<line x1="20" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-dasharray="3 5"/>' % (y, W - 20, y, LINE))
    # cards and slot connectors
    for k, c in enumerate(CARDS):
        x = SX + SP * k
        if c is None:
            o.append(rect(x, 132, SW, 180, 'none', LINE, ' stroke-dasharray="6 5"'))
            o.append(text(x + SW // 2, 218, 'free', 's'))
            o.append(text(x + SW // 2, 236, 'future card', 's'))
        else:
            name, lines, fill, stroke = c
            o.append(rect(x, 132, SW, 180, fill, stroke))
            o.append(text(x + SW // 2, 158, name, 'b'))
            for i, ln in enumerate(lines):
                o.append(text(x + SW // 2, 184 + 18 * i, ln, 's'))
        o.append('<line x1="%d" y1="312" x2="%d" y2="346" stroke="%s" stroke-width="1.4"/>' % (x + SW // 2, x + SW // 2, INK))
        o.append(rect(x + 8, 346, SW - 16, 36, '#eceff3', INK))
        o.append(text(x + SW // 2, 369, 'slot %d' % k, 'b'))
    # panels
    for a, b_, name, sub in PANELS:
        x0, x1 = SX + SP * a, SX + SP * b_ + SW
        o.append(rect(x0, 30, x1 - x0, 58, '#e4f3e4', '#3b9d5b'))
        o.append(text((x0 + x1) // 2, 55, name, 'b'))
        o.append(text((x0 + x1) // 2, 74, sub, 's'))
        for k in range(a, b_ + 1):
            xm = SX + SP * k + SW // 2
            o.append('<line x1="%d" y1="88" x2="%d" y2="132" stroke="#3b9d5b" stroke-width="1.4" stroke-dasharray="2 3"/>' % (xm, xm))
    o.append(text(SX + SW // 2 + 8, 104, 'FFC cable', 's', 'start'))
    # stand-alone board
    x = SX + SP * 4 + 40
    o.append(rect(x, 30, SP + SW - 40, 58, '#f1eef8', '#7a5fc0'))
    o.append(text(x + (SP + SW - 40) // 2, 55, 'APM', 'b'))
    o.append(text(x + (SP + SW - 40) // 2, 74, 'stand-alone, not a card', 's'))
    # backplane board with its blocks and the bus lanes under the slots
    o.append(rect(170, 408, W - 200, 200, '#f3f6ee', '#6b8a3a'))
    o.append(text(182, 428, 'BACKPLANE', 'b', 'start'))
    o.append(rect(182, 440, 58, 44, '#ffffff', INK)); o.append(text(211, 459, 'power', 's')); o.append(text(211, 475, 'entry', 's'))
    o.append(rect(182, 492, 58, 44, '#ffffff', INK)); o.append(text(211, 511, 'Ethernet', 's')); o.append(text(211, 527, 'switch', 's'))
    o.append(rect(182, 544, 58, 44, '#ffffff', INK)); o.append(text(211, 563, 'clock,', 's')); o.append(text(211, 579, 'expander', 's'))
    xe = SX + SP * 5 + SW
    for i, (col, label) in enumerate(BUSES):
        y = 446 + 27 * i
        o.append('<line x1="240" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="3"/>' % (y, xe, y, col))
        for k in range(6):
            xm = SX + SP * k + SW // 2 - 25 + 10 * i
            o.append('<circle cx="%d" cy="%d" r="3.2" fill="%s"/>' % (xm, y, col))
        lx, ly = 190 + 440 * (i // 3), 636 + 20 * (i % 3)
        o.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="3"/>' % (lx, ly - 4, lx + 22, ly - 4, col))
        o.append(text(lx + 30, ly, label, 's', 'start'))
    for k in range(6):
        for i, (col, _) in enumerate(BUSES):
            xm = SX + SP * k + SW // 2 - 25 + 10 * i
            o.append('<line x1="%d" y1="382" x2="%d" y2="%d" stroke="%s" stroke-width="1.2" opacity="0.55"/>' % (xm, xm, 446 + 27 * i, col))
    head = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="system-ui, sans-serif">'
            '<style>.t{font-size:13px;fill:%s}.b{font-size:13px;font-weight:600;fill:%s}.s{font-size:11.5px;fill:%s}'
            '.lvl{font-size:15px;font-weight:700;fill:%s}</style>'
            % (W, H, W, H, INK, INK, SOFT, INK))
    os.makedirs(os.path.dirname(SVG), exist_ok=True)
    open(SVG, 'w', encoding='utf-8').write(head + ''.join(o) + '</svg>\n')
    print('sysmap: -> ' + os.path.relpath(SVG, REPO))


if __name__ == '__main__':
    main()
