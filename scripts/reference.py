"""Independent standard-library comparison for well-formed input."""
from decimal import Decimal
import csv
import sys
from generate import add, save


def aggregate(path, dest):
    totals = {}
    with open(path, encoding='utf-8', newline='') as src:
        for name, field in csv.reader(src):
            add(totals, name, int(Decimal(field) * 10))
    save(totals, dest)


if __name__ == '__main__':
    aggregate(*sys.argv[1:])
