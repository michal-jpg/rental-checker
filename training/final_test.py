"""The final test: totals only, and every run is logged in evaluation/locked_runs.log.

    training/.venv/bin/python training/final_test.py                the four voting models
    training/.venv/bin/python training/final_test.py old.safetensors   any other saved model, for comparison

Choose the settings and the warning limit before running this. Changing the model because of these numbers would
turn the test into practice.
"""

import hashlib
import json
import sys

import herbert as H  # also puts evaluation/ on the path

import clauses as exam


def sealed() -> list[dict]:
    data = (exam.HERE / "court_sealed_2.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != (exam.HERE / "court_sealed_2.sha256").read_text().split()[0]:
        raise SystemExit("court_sealed_2.json has changed since it was sealed. Its results would mean nothing.")
    return json.loads(data)


def groups() -> dict[str, list[dict]]:
    court = json.loads((exam.HERE / "court_clauses.json").read_text())
    by = lambda label: [{"id": c["id"], "text": c["text"], "type": None, "sketchy": c[label] == "suspicious"} for c in court if c[label] in ("suspicious", "fair")]  # noqa: E731
    return {"sealed rulings": sealed(),
            "locked clauses": exam.load("locked"),
            "27 court clauses, owner's labels": by("owner_label"),
            "27 court clauses, by definition": by("definition_label")}


def main() -> None:
    names = sys.argv[1:]
    exam.log_locked_run("final test", "HerBERT " + (" ".join(names) or f"{H.VOTERS} voting models"))
    checker = H.load([H.HERE / "models" / n for n in names] or H.SAVED)
    for name, clauses in groups().items():
        r = exam.score(checker.classify, clauses)
        print(f"{name}: found {r['found']}/{r['sketchy']}, false alarms {r['false_alarms']}/{r['fair']}")


if __name__ == "__main__":
    main()
