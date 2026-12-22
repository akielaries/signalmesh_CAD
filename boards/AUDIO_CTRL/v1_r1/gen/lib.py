import os
import re
import shutil
import sys
import tempfile

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'MAIN_COMPUTE_BOARD', 'v1_r1', 'gen'))
from mklib import symbol  # noqa: E402
from sx import Q, dump  # noqa: E402

# project libraries for the audio control panel: the OSC_CTRL parts copied out of the shared my_footprints
# library (so the project opens on its own), the 10 pin GCT connector derived from the 20 pin one, and the
# symbols. 3d models go to 3dmodels/ and are referenced through KIPRJMOD. usage: lib.py
SRC = '/home/akiel/trunk/pub/my_footprints'
PRJ = os.path.join(HERE, '..')
PRETTY = os.path.join(PRJ, 'AUDIO_CTRL.pretty')
MODELS = os.path.join(PRJ, '3dmodels')
# footprint -> (vendor step, offset, rotation), as used on the OSC_CTRL board
FPS = {
    'Potentiometer_Bourns_PTA4543_Single_Slide': ('PTA4543-2015DPA103--3DModel-STEP-269445.STEP', (29, -1.8, 0), (-90, 0, 0)),
    'Potentiometer_Piher_PC-16_Single_Horizontal': ('WH148-1A-2-18T-L20--3DModel-STEP-269445.STEP', (0, 5, 0), (-90, 0, -90)),
    'SW_SRBM149501': ('SRBM149501.step', (0, 0, 0), (-90, 0, 0)),
    'GCT_FFC2B28-20-G': ('FFC2B28-20-G--3DModel-STEP-56544.STEP', (0, 0, 0), (-90, 0, 0)),
}


def gct10(text):
    # FFC2B28-10-G from the 20 pin land pattern: same pitch, pad and tab sizes, body 2.5 mm per 5 pins
    # shorter (verify against the GCT drawing before ordering)
    out = []
    for line in text.split('\n'):
        m = re.match(r'\s*\(pad (\d+) ', line)
        if m and int(m.group(1)) > 10:
            continue
        if m:
            n = int(m.group(1))
            line = re.sub(r'\(at [-\d.]+ -1.25\)', '(at %.2f -1.25)' % (-2.25 + 0.5 * (n - 1)), line)
        line = line.replace('(at 5.7 1.25)', '(at 3.2 1.25)').replace('(at -5.7 1.25)', '(at -3.2 1.25)')
        for a, z in (('6.25', '3.75'), ('6.0', '3.5'), ('5.3', '2.8'), ('5.15', '2.65'), ('4.75 -2.4', '2.25 -2.4'),
                     ('4.65 -2.4', '2.15 -2.4')):
            line = re.sub(r'(?<![\d.])%s(?![\d])' % re.escape(a), z, line)
        out.append(line)
    return '\n'.join(out).replace('GCT_FFC2B28-20-G', 'GCT_FFC2B28-10-G')


def footprints():
    os.makedirs(PRETTY, exist_ok=True)
    os.makedirs(MODELS, exist_ok=True)
    tmp = tempfile.mkdtemp(suffix='.pretty')
    for name in FPS:
        shutil.copy(os.path.join(SRC, name + '.kicad_mod'), tmp)
    open(os.path.join(tmp, 'GCT_FFC2B28-10-G.kicad_mod'), 'w').write(
        gct10(open(os.path.join(SRC, 'GCT_FFC2B28-20-G.kicad_mod')).read()))
    for name in list(FPS) + ['GCT_FFC2B28-10-G']:
        f = pcbnew.FootprintLoad(tmp, name)
        f.Models().clear()
        if name in FPS:
            step, off, rot = FPS[name]
            shutil.copy(os.path.join(SRC, step), MODELS)
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = '${KIPRJMOD}/3dmodels/' + step
            m.m_Offset = pcbnew.VECTOR3D(*off)
            m.m_Rotation = pcbnew.VECTOR3D(*rot)
            f.Models().push_back(m)
        pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP).FootprintSave(PRETTY, f)
    shutil.rmtree(tmp)


def symbols():
    sw = symbol('SRBM149501', 'S', 'AUDIO_CTRL:SW_SRBM149501',
                left=[('1F', 'COM', 'passive')],
                right=[('2F', 'P1', 'passive'), ('3F', 'P2', 'passive'), ('4F', 'P3', 'passive'),
                       ('5F', 'P4', 'passive')],
                bottom=[('%dR' % i, 'NC', 'no_connect') for i in range(1, 6)],
                desc='Alps SRBM149501 rotary switch, 1 pole 4 positions, edge mount (R row is mechanical)')
    syms = [sw]
    for n in (10, 20):
        syms.append(symbol('FFC2B28-%d-G' % n, 'J', 'AUDIO_CTRL:GCT_FFC2B28-%d-G' % n,
                           left=[(str(i), str(i), 'passive') for i in range(1, n + 1)],
                           right=[('S1', 'S1', 'passive'), ('S2', 'S2', 'passive')],
                           desc='GCT FFC2B28-%d-G, %d pin 0.5 mm FFC, contacts top and bottom' % (n, n)))
    lib = ['kicad_symbol_lib', ['version', 20251024], ['generator', Q('kicad_symbol_editor')],
           ['generator_version', Q('10.0')]] + syms
    open(os.path.join(PRJ, 'AUDIO_CTRL.kicad_sym'), 'w').write(dump(lib) + '\n')


footprints()
symbols()
open(os.path.join(PRJ, 'fp-lib-table'), 'w').write(
    '(fp_lib_table\n\t(version 7)\n\t(lib (name "AUDIO_CTRL") (type "KiCad") (uri "${KIPRJMOD}/AUDIO_CTRL.pretty") '
    '(options "") (descr "audio control panel footprints"))\n)\n')
open(os.path.join(PRJ, 'sym-lib-table'), 'w').write(
    '(sym_lib_table\n\t(version 7)\n\t(lib (name "AUDIO_CTRL") (type "KiCad") (uri "${KIPRJMOD}/AUDIO_CTRL.kicad_sym") '
    '(options "") (descr "audio control panel symbols"))\n)\n')
print('libraries written to', os.path.abspath(PRJ))
