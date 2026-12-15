"""Run separate child processes so peak RSS is per version, outside timed rounds."""
import csv
import os
from pathlib import Path
import sys

os.chdir(Path(__file__).resolve().parents[1])
mode = 'quick' if '--quick' in sys.argv else 'full'
if sys.platform not in ('darwin','linux'):
    raise SystemExit('Peak RSS units implemented for macOS and Linux only')
actions = [(os.POSIX_SPAWN_OPEN,1,os.devnull,os.O_WRONLY,0)]
with open(f'results/{mode}/memory.csv','w',newline='') as f:
    w = csv.writer(f)
    w.writerow(['case','version','round','peak_MiB','minor_faults','major_faults'])
    for case in ('few','base','many'):
        for v in ('v3','v4'):
            exe = f'build/{v}'
            for r in range(1,4):
                pid = os.posix_spawn(exe,[exe,f'build/{mode}/{case}.csv'],os.environ,
                                     file_actions=actions)
                _,status,usage = os.wait4(pid,0)
                if status:
                    raise RuntimeError((v,case,status))
                mib = usage.ru_maxrss/(2**20 if sys.platform=='darwin' else 1024)
                w.writerow([case,v,r,mib,usage.ru_minflt,usage.ru_majflt])
