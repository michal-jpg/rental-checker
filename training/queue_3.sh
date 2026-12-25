#!/bin/sh
# Second round, part two: wording aimed at what was still missed, then two more seeds of the kept setup for the four voters.
cd "$(dirname "$0")/.." || exit 1
while pgrep -f "training/autoresearch.py" >/dev/null; do sleep 20; done
run() { training/.venv/bin/python training/autoresearch.py "$@" 2>&1 | grep -v Loading; }
run "dry and retold clauses, aimed at the misses" dry=1
run "the kept setup with two more seeds" first=3
