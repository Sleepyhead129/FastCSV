#!/bin/sh
set -eu
cd "$(dirname "$0")"
mode=full
for arg in "$@"; do
    if [ "$arg" = "--quick" ]; then mode=quick; fi
done
mkdir -p "results/$mode"
make -B -j 4 all levels profile
python3 tests/test.py > "results/$mode/tests.txt"
cat "results/$mode/tests.txt"
python3 scripts/bench.py "$@"
python3 scripts/memory.py "$@"
python3 scripts/report.py "$mode"
