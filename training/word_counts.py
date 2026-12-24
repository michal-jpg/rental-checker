"""The simplest model that learns: naive Bayes, which only counts words. Anything bigger has to beat it.

    python training/word_counts.py
"""

import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "evaluation")]

import clauses as exam  # noqa: E402
import generate_clauses  # noqa: E402


def features(text: str) -> set[str]:
    """Word beginnings (Polish endings change with grammar), alone and in pairs."""
    words = [w[:5] for w in re.findall(r"[a-z]+", text.translate(generate_clauses.PLAIN).lower())]
    return {*words, *(" ".join(pair) for pair in zip(words, words[1:]))}


def train(rows: list[dict]):
    clauses, seen = Counter(), defaultdict(Counter)
    for row in rows:
        clauses[row["type"]] += 1
        seen[row["type"]].update(features(row["text"]))
    known = set().union(*seen.values())

    def classify(text: str) -> str | None:
        def likelihood(kind):
            return math.log(clauses[kind]) + sum(math.log((seen[kind][f] + 0.5) / (clauses[kind] + 1)) for f in features(text) & known)
        return max(clauses, key=likelihood)

    return classify


def grade(classify, rows: list[dict]) -> str:
    sketchy, fair = [r for r in rows if r["type"]], [r for r in rows if not r["type"]]
    return (f"flagged {sum(classify(r['text']) is not None for r in sketchy)}/{len(sketchy)} sketchy "
            f"({sum(classify(r['text']) == r['type'] for r in sketchy)} with the right type), "
            f"{sum(classify(r['text']) is not None for r in fair)}/{len(fair)} false alarms")


if __name__ == "__main__":
    model = train(generate_clauses.clauses("train", generate_clauses.COPIES["train"]))
    dev = [{"text": c["text"], "type": c["type"] if c["sketchy"] else None} for c in exam.load("dev")]
    for name, rows in (("practised", generate_clauses.clauses("train", generate_clauses.COPIES["train"])), ("new wordings", generate_clauses.clauses("valid", 1)), ("development test", dev)):
        print(f"{name}\n  word counts: {grade(model, rows)}\n  fixed rules: {grade(exam.by_rules, rows)}")
