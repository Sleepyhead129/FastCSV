from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import subprocess
import random

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from reference import aggregate
from generate import decimal

versions = [ROOT / 'build' / f'v{i}' for i in range(5)]
rng = random.Random(28)
numbers = [decimal(n) for n in range(-999,1000)]
examples = [
    b'', b'x,0.0', b'a,00.0\r\nb,-0.0\r\na,00.1\r\nb,-0.1',
    '北京,-99.9\nSão Paulo,0.0\n北京,99.9\n'.encode(),
    b'Z'*8192 + b',10.1\nZ,42.0\n' + b'Z'*8192 + b',-0.1',
    (ROOT / 'data/hko2024.csv').read_bytes(),
    ''.join(f'{i},{n}\n' for i,n in enumerate(numbers)).encode(),
    ''.join(f'long-{"x"*31}-{rng.randrange(7500)},{rng.choice(numbers)}\n'
            for _ in range(40000)).encode(),
    b'pos,0.1\npos,0.2\nneg,-0.1\nneg,-0.2\n' * 10000
]
bad = [b'',b',1.0',b'abc',b'abc,',b'a,1',b'a,100.0',b'a,1.00',b'a,.0',
       b'a,-',b'a,nan',b'a,1e0',b'a,1.0,',b'a, 1.0',b'a,1.x',b'a,1.0\x00',
       b'a\x00b,1.0',b'"abc",2.0',b'a\rb,0.0',b'a,+1.0',b'a,--1.0']
with TemporaryDirectory() as td:
    f, ref = Path(td) / 'test.csv', Path(td) / 'ref.csv'
    for i, payload in enumerate(examples):
        f.write_bytes(payload)
        aggregate(f, ref)
        for exe in versions:
            result = subprocess.check_output([exe, f])
            if result != ref.read_bytes():
                raise RuntimeError((exe, i, result[:200], ref.read_bytes()[:200]))
    for payload in bad:
        f.write_bytes(b'OK,1.2\n' + payload + b'\n')
        for exe in versions:
            r = subprocess.run([exe,f], capture_output=True)
            if r.returncode != 1 or r.stdout or b'row 2:' not in r.stderr:
                raise RuntimeError((exe, payload, r))
    for exe in versions:
        if subprocess.run([exe, str(f)+'.missing'], capture_output=True).returncode != 2:
            raise RuntimeError(exe)
print(f'PASS {len(versions)} versions x ({len(examples)} valid + {len(bad)} invalid + 1 missing file)')
