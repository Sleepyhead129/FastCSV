"""Seeded CSV generator. The oracle is accumulated independently as integer tenths."""
import argparse
import csv
from pathlib import Path
import random


def decimal(v):
    return ('-' if v < 0 else '') + f'{abs(v)//10}.{abs(v)%10}'


def add(totals, key, value):
    if key in totals:
        s = totals[key]
        if value < s[0]:
            s[0] = value
        if value > s[1]:
            s[1] = value
        s[2] += value
        s[3] += 1
    else:
        totals[key] = [value, value, value, 1]


def save(totals, path):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['station','min','mean','max','count','sum_tenths'])
        for key, (lo, hi, total, n) in sorted(totals.items()):
            q, rem = divmod(abs(total), n)
            mean = (q + (2*rem >= n)) * (-1 if total < 0 else 1)
            w.writerow([key, decimal(lo), decimal(mean), decimal(hi), n, total])


def generate(path, rows, stations, seed=42, expected=None):
    if not 0 <= rows <= 10**9 or not 1 <= stations <= 10**6:
        raise ValueError('expected 0..10^9 rows, 1..10^6 stations')
    rng = random.Random(seed)
    names = [f'Station-{i:06}' for i in range(stations)]
    temps = [',' + decimal(i) + '\n' for i in range(-500, 501)]
    totals = {}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as f:
        for _ in range(rows):
            name = rng.choice(names)
            j = rng.randrange(len(temps))
            f.write(name + temps[j])
            if expected is not None:
                add(totals, name, j - 500)
    if expected is not None:
        save(totals, expected)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, default=Path('data/measurements.csv'))
    p.add_argument('--rows', type=int, default=1_000_000)
    p.add_argument('--stations', type=int, default=1000)
    p.add_argument('--seed', type=int, default=42)
    a = p.parse_args()
    generate(a.output, a.rows, a.stations, a.seed)
