import sys
import uuid

# board title block in the apm style, on the back silkscreen: figlet slant board name, project / board /
# version / date, design credit and repository links. inserted as text into the board file (kicad redraws
# the glyphs). usage: titleblock.py <board> <art file> <board title> <version line> <x> <y>
# x, y: right / top edge of the block seen from the front (back text is mirrored, so it grows to the left)
PCB, ART, TITLE, VER = sys.argv[1:5]
X, Y = float(sys.argv[5]), float(sys.argv[6])
esc = lambda s: s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def text(s, y, size, bold=False, italic=False, face=None, thick=None):
    font = ['(face "%s")' % face] if face else []
    font.append('(size %s %s)' % (size, size))
    if thick:
        font.append('(thickness %s)' % thick)
    if bold:
        font.append('(bold yes)')
    if italic:
        font.append('(italic yes)')
    return ('\t(gr_text "%s"\n\t\t(at %.3f %.3f 0)\n\t\t(layer "B.SilkS")\n\t\t(uuid "%s")\n\t\t(effects\n\t\t\t(font\n\t\t\t\t%s\n'
            '\t\t\t)\n\t\t\t(justify left bottom mirror)\n\t\t)\n\t)\n' % (esc(s), X, y, uuid.uuid4(), '\n\t\t\t\t'.join(font)))


art = open(ART).read().rstrip('\n').rstrip()
art = '\n'.join(l.rstrip() for l in art.split('\n') if l.strip()) + '\n'
blocks = [
    text(art, Y + 3.6, 0.4, bold=True, face='Nimbus Mono PS', thick=0.05),
    text('signalmesh\n%s\n%s' % (TITLE, VER), Y + 7.4, 0.6, bold=True),
    text('Designed in San Francisco, CA\nby Akiel Aries', Y + 9.6, 0.5, italic=True),
    text('github.com/akielaries/signalmesh\ngithub.com/akielaries/signalmesh_CAD', Y + 11.6, 0.4, bold=True, thick=0.05),
]
t = open(PCB).read().rstrip()
assert t.endswith(')')
open(PCB, 'w').write(t[:-1] + ''.join(blocks) + ')\n')
print('title block added at %.1f, %.1f' % (X, Y))
