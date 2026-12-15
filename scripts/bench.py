"""Single-process, randomized paired rounds. Checking and instrumentation are untimed."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import statistics as stats
import subprocess
import sys
import time

from generate import generate

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
p = argparse.ArgumentParser()
p.add_argument('--quick', action='store_true')
p.add_argument('--repeats', type=int)
args = p.parse_args()
n = args.repeats if args.repeats is not None else (3 if args.quick else 5)
if n < 2:
    p.error('at least 2 repeats')
out = Path('results/quick' if args.quick else 'results/full')
out.mkdir(parents=True, exist_ok=True)
scratch = Path('build') / out.name
scratch.mkdir(parents=True, exist_ok=True)
versions = ['v0','v1','v2','v3','v4']
plan = [('small',100_000,1000,versions),
        ('base',1_000_000,1000,versions + ['o1','o2','python']),
        ('few',1_000_000,100,['v3','v4']),
        ('many',1_000_000,100_000,['v3','v4']),
        ('large',10_000_000,1000,versions)]
seed = 42
rng = random.Random(741)


def digest(path):
    h = hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda: f.read(1<<20), b''):
            h.update(block)
    return h.hexdigest()


def command(*args):
    return subprocess.check_output(args, text=True).strip()


env = dict(machine=platform.machine(), system=platform.system(), release=platform.release(),
           os_version=platform.mac_ver()[0], logical_cpus=os.cpu_count(), python=sys.version,
           compiler=command('clang++','--version'), make=command('make','-Bn','all','levels','profile'),
           repeats=n, warmup=1, seed=seed, order_seed=741,
           source={str(s):digest(s) for s in [Path('src/main.cpp'),Path('Makefile'),
                   Path('scripts/bench.py'),Path('scripts/generate.py'),Path('scripts/reference.py')]})
(out/'environment.json').write_text(json.dumps(env, indent=2)+'\n')
summary = []
tmp = scratch/'output.csv'
with (out/'raw.csv').open('w',newline='') as rf, (out/'manifest.csv').open('w',newline='') as mf, \
     (out/'profile.csv').open('w',newline='') as pf:
    raw,manifest,profile = map(csv.writer,[rf,mf,pf])
    raw.writerow(['case','round','position','version','seconds','user_s','system_s','MB_s','rows_s','output_sha256'])
    manifest.writerow(['case','rows','station_pool','bytes','seed','input_sha256','expected_sha256'])
    profile.writerow(['case','version','round','read_ns','parse_ns','update_ns'])
    for case, rows, stations, names in plan:
        if args.quick:
            rows //= 10
        path = scratch / f'{case}.csv'
        expected = out / f'{case}_expected.csv'
        print(f'{case}: {rows:,} rows / {stations:,} stations',flush=True)
        generate(path,rows,stations,seed,expected)
        size = path.stat().st_size
        checksum = digest(expected)
        manifest.writerow([case,rows,stations,size,seed,digest(path),checksum])
        mf.flush()
        times = {name:[] for name in names}
        for r in range(n+1):
            order = rng.sample(names,len(names))
            for pos, name in enumerate(order):
                py = name == 'python'
                cmd = ([sys.executable,'scripts/reference.py',path,tmp] if py else [f'build/{name}',path])
                with open(os.devnull if py else tmp,'wb') as f:
                    before = resource.getrusage(resource.RUSAGE_CHILDREN)
                    start = time.perf_counter_ns()
                    subprocess.run(cmd, stdout=f,check=True)
                    t = (time.perf_counter_ns()-start)/1e9
                    after = resource.getrusage(resource.RUSAGE_CHILDREN)
                if digest(tmp) != checksum:
                    raise RuntimeError(f'{name} failed {case} at round {r}')
                if r:
                    times[name].append(t)
                    raw.writerow([case,r,pos+1,name,t,after.ru_utime-before.ru_utime,
                                  after.ru_stime-before.ru_stime,size/1e6/t,rows/t,checksum])
            rf.flush()
        for name, vals in times.items():
            med = stats.median(vals)
            summary.append([case,rows,stations,name,med,stats.mean(vals),stats.stdev(vals),
                            size/1e6/med,rows/med,stats.median(times.get('v1',times['v3']))/med])
            print(f'  {name:7} {med:.5f}s {size/1e6/med:.1f} MB/s',flush=True)
        if case in ('base','many','few'):
            for i in ([1,2,3,4] if case=='base' else [3,4]):
                for r in range(1,4):
                    with tmp.open('wb') as f:
                        sample = subprocess.run([f'build/profile{i}',path],stdout=f,
                                                stderr=subprocess.PIPE,check=True)
                    if digest(tmp) != checksum:
                        raise RuntimeError('profile output mismatch')
                    profile.writerow([case,f'v{i}',r,*map(int,sample.stderr.decode().split(','))])
            pf.flush()
with (out/'summary.csv').open('w',newline='') as f:
    w = csv.writer(f)
    w.writerow(['case','rows','station_pool','version','median_s','mean_s','stdev_s','MB_s',
                'rows_s','speedup_vs_v1_or_v3_if_absent'])
    w.writerows(summary)
print('All output hashes verified.',flush=True)
