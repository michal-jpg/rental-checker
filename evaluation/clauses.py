"""Sketchy clauses and their fair lookalikes: what a trained model must beat.

    python evaluation/clauses.py             keyword rules on the development clauses
    python evaluation/clauses.py --locked    final test: only totals, and every use is logged

Each sketchy type has fair clauses about the same topic. A checker that flags everything about
painting finds every sketchy painting clause, and is useless.
"""

import argparse
import hashlib
import json
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
TYPES = {
    "fixed_charge": "a set price for damage, whatever the repair costs",
    "mandatory_painting": "painting paid by the tenant even if nothing is dirty",
    "short_notice_entry": "the landlord may come without agreeing a time first",
    "living_restrictions": "limits on ordinary living that go beyond protecting the flat",
    "whole_deposit_lost": "the whole deposit lost for a small breach or any damage",
}

# The starting score: plain keyword rules, written from the development clauses only.
MONEY = r"\d[\d ]*(?:,\d\d)? ?(?:zł|pln|złotych)"
RULES = {
    "fixed_charge": rf"(?:za każd|każd\w+ uszkodz|od sztuki|ryczałt).*{MONEY}|{MONEY}.*(?:od sztuki|niezależnie od|bez względu na)",
    "mandatory_painting": r"(?:malowa|maluj|odśwież|odnow)(?!.*(?:szkod|zabrudz|swój koszt)).*(?:zawsze|nawet jeśli|zobowi[ąa]zany|kolejnego)"
                          r"|(?:zobowi[ąa]zany|zatrzymuje).*(?:malowa|odśwież|odnow)",
    "short_notice_entry": r"bez uprzedzenia|dowolnej porze|tego samego dnia|godzinn\w+ zapowiedz",
    "living_restrictions": r"(?:zabrania się|zabrania sie|zakazuje się|nie może|wymaga).*(?:gości|mebl|wystroj|gotowan|nocowan|bliski)"
                           r"|nocowan.*wymaga",
    "whole_deposit_lost": r"(?:jakiejkolwiek|utrat\w+ całej|w całości, jeśli|pełnej kwoty|przepada).*kaucj|kaucj.*(?:przepada|przypada)",
}


def by_rules(text: str) -> str | None:
    """The first sketchy type whose words appear, or None."""
    return next((kind for kind, pattern in RULES.items() if re.search(pattern, text.lower())), None)


def load(name: str) -> list[dict]:
    data = (HERE / f"clauses_{name}.json").read_bytes()
    if name == "locked" and hashlib.sha256(data).hexdigest() != (HERE / "clauses_locked.sha256").read_text().split()[0]:
        raise SystemExit("clauses_locked.json has changed since it was locked. Its results would mean nothing.")
    return json.loads(data)


def score(classify: Callable[[str], str | None], clauses: list[dict]) -> dict:
    """classify(text) names a sketchy type, or returns None for a fair clause."""
    answers = [(c, classify(c["text"])) for c in clauses]
    return {
        "found": sum(c["sketchy"] and a is not None for c, a in answers),
        "right_type": sum(c["sketchy"] and a == c["type"] for c, a in answers),
        "sketchy": sum(c["sketchy"] for c in clauses),
        "false_alarms": sum(not c["sketchy"] and a is not None for c, a in answers),
        "fair": sum(not c["sketchy"] for c in clauses),
        "wrong": [(c["id"], a, c["text"]) for c, a in answers if (a is not None) != c["sketchy"]],
    }


def log_locked_run(what: str, who: str) -> None:
    with open(HERE / "locked_runs.log", "a") as log:
        log.write(f"{datetime.now():%Y-%m-%d %H:%M}  {what}  {who}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--locked", action="store_true", help="use the final clauses; the run is logged")
    args = parser.parse_args()
    if args.locked:
        log_locked_run("clauses", "keyword rules")
    r = score(by_rules, load("locked" if args.locked else "dev"))
    print(f"Sketchy clauses found:         {r['found']} of {r['sketchy']} (right type: {r['right_type']})")
    print(f"Fair clauses wrongly flagged:  {r['false_alarms']} of {r['fair']}")
    if not args.locked:
        for id_, answer, text in r["wrong"]:
            print(f"  {id_}  said {answer or 'fair'}: {text}")


if __name__ == "__main__":
    main()
