#!/bin/bash
# The second round of experiments, in order. Each line changes one thing from the best setup so far.
cd "$(dirname "$0")/.." || exit 1
try() { caffeinate -i training/.venv/bin/python training/autoresearch.py "$@" 2>&1 | grep -v Loading; }
try "starting point: the data of the first round"
try "real leases: traps three times, 1,500 fair clauses" lease_traps=3 lease_fair=1500
try "long clauses with the bad part buried" long=1
try "all fair clauses of the real leases" lease_fair=3400
try "real traps six times" lease_traps=6
try "judge by the most suspicious word" pool=max
try "two readings must agree" rdrop=1
