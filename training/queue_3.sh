#!/bin/sh
# Second round, part two: wording aimed at what was still missed, then two more seeds of the kept setup for the four voters.
cd "$(dirname "$0")/.." || exit 1
while pgrep -f "training/autoresearch.py" >/dev/null; do sleep 20; done
run() { training/.venv/bin/python training/autoresearch.py "$@" 2>&1 | grep -v Loading; }
run "dry and retold clauses, aimed at the misses" dry=1
# The two extra seeds, one at a time: the first run of the pair was stopped halfway, after seed 3 was saved.
run "the kept setup with a third seed" first=3 seeds=1
run "the kept setup with a fourth seed" first=4 seeds=1
