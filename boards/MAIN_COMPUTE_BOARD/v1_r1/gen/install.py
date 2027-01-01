import glob, os, subprocess, filecmp, shutil, sys
# install.py <new board> <expected current copy> <backup name>: gated install of the compute board
R = '/home/akiel/trunk/pub/signalmesh_CAD/boards/MAIN_COMPUTE_BOARD'; S = os.environ['MCB_SCRATCH']  # dir that holds inst.kicad_pcb, the last installed copy
board = R + '/v1_r1/MAIN_COMPUTE_BOARD.kicad_pcb'; new, exp, bak = sys.argv[1:4]
lck = [f for f in glob.glob(R + '/v1_r1/*') + glob.glob(R + '/v1_r1/.*') if f.endswith('.lck')]
run = subprocess.run(['pgrep', '-x', 'kicad|pcbnew|eeschema'], capture_output=True, text=True).stdout.split()
same = filecmp.cmp(board, exp, shallow=False)
if not lck and not run and same:
    shutil.copy(board, R + '/checkpoints/' + bak); shutil.copy(new, board); shutil.copy(new, S + '/inst.kicad_pcb'); print('INSTALLED, backup checkpoints/' + bak)
else:
    shutil.copy(new, R + '/v1_r1/MAIN_COMPUTE_BOARD.next.kicad_pcb'); print('NOT installed (locks %s, kicad %s, unchanged %s); wrote MAIN_COMPUTE_BOARD.next.kicad_pcb' % (lck, run, same))
