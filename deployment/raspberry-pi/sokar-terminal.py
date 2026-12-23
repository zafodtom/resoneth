#!/usr/bin/env python3
import time
import shutil
import sys

logo = [
'       ▄                  ▄',
'       ▀██              ██▀',
'         ▀█ █▄      ▄█ █▀',
'         ▄▄ ▄██    ██▄ ▄▄',
'          ██████████████',
'           ███ ▀▀▀▀ ███',
'          ▄█▄▄      ▄▄█▄',
'      ▄▄████▀        ▀████▄▄',
'    ▄▄▄▄ █████▀▄  ▄▀█████ ▄▄▄▄',
'  ▀▀▀▀  ▀▀▀ ▀▀██▄▄██▀▀ ▀▀▀  ▀▀▀▀',
'              ▄████▄',
'              ▀█  █▀',
'                ██',
'                ▀▀',
]
lines = [*[(s.ljust(34),34) for s in logo], ('',0),
('█████  █████  ██  ██  █████  █████',34),
('██     ██ ██  ██ ██   ██ ██  ██ ██',34),
('█████  ██ ██  ████    █████  █████',34),
('   ██  ██ ██  ██ ██   ██ ██  ██ ██',34),
('█████  █████  ██  ██  ██ ██  ██  ██',34),
('',0),('HIGH FIDELITY AUDIO TERMINAL',0),('━'*52,0),
('█▀█ █▀▀ █▀▀ █▀█ █▄ █ █▀▀ ▀█▀ █ █',31),
('█▀▄ ██▄ ▄▄█ █▄█ █ ▀█ ██▄  █  █▀█',31),
('',0),('',0),('by zafod',0)]
cols, rows = (100,30) if '--lcd' in sys.argv else shutil.get_terminal_size((100,30))
if cols < 52 or rows < 29:
    sys.exit('Terminal must be at least 52 columns x 29 rows.')
top = (rows-len(lines))//2+1

def put(row,s,width=0):
    col=max(1,(cols-(width or len(s)))//2+1)
    sys.stdout.write(f'\033[{row};{col}H{s}')

try:
    sys.stdout.write('\033[2J\033[H\033[?25l\033[1;33;40m')
    for i,(s,w) in enumerate(lines):
        put(top+i,s,w)
    for i in range(120):
        p=i%36
        p=min(p,36-p)
        put(top+len(lines)-2,'[ '+'─'*p+'■■■■■'+'─'*(18-p)+' ]')
        sys.stdout.flush()
        time.sleep(.25)
except KeyboardInterrupt:
    pass
finally:
    sys.stdout.write(f'\033[0m\033[?25h\033[{rows};1H')
    sys.stdout.flush()
