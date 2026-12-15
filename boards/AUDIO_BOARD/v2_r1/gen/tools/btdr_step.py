# approximate 3d body for the belton btdr-2h reverb module, for the 3d viewer and fit checks only: a module
# board raised on its pins with a block for its parts. outline from the footprint's fab layer (kicad y is
# down, step y is up). run: freecadcmd btdr_step.py
import Part
X0, X1, Y0, Y1 = -6.5, 31.74, -25.12, 4.0
board = Part.makeBox(X1 - X0, Y1 - Y0, 1.6, App.Vector(X0, -Y1, 3.0))
parts = Part.makeBox(X1 - X0 - 3.0, Y1 - Y0 - 3.0, 6.0, App.Vector(X0 + 1.5, -Y1 + 1.5, 4.6))
pins = [Part.makeCylinder(0.32, 3.0, App.Vector(x, 0, 0)) for x in (0.0, 2.54, 5.08, 20.16, 22.7, 25.24)]
shape = board.fuse(parts)
for p in pins:
    shape = shape.fuse(p)
shape.exportStep('/home/akiel/trunk/pub/signalmesh_CAD/boards/AUDIO_BOARD/v2_r1/3dmodels/Reverb_BTDR-2H.step')
