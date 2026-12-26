#!/bin/sh
# Second round, last part: the fourth voter, then two more ideas on top of the new pairs.
# If one of them is kept, the third and fourth voters are trained again with the new setup.
cd "$(dirname "$0")/.." || exit 1
run() { training/.venv/bin/python training/autoresearch.py "$@" 2>&1 | grep -v Loading; }
before=$(cksum < training/autoresearch_2_best.json)
run "the kept setup with a fourth seed" first=4 seeds=1
run "most suspicious word, with the new pairs" pool=max
run "two more rounds, with the new pairs" epochs=7
if [ "$before" != "$(cksum < training/autoresearch_2_best.json)" ]; then
  run "the new kept setup with a third seed" first=3 seeds=1
  run "the new kept setup with a fourth seed" first=4 seeds=1
fi
echo "queue finished"
