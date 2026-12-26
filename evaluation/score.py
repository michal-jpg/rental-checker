"""Grades an AI model on made-up leases whose correct answers were written first.

    python evaluation/score.py --ai local              development set
    python evaluation/score.py --ai local --locked     final test: every use is logged

"AI" here only means the reading step. Masking, checking and the legal rules are the app's own code.
"""

import argparse
import hashlib
import json
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]

from rental_checker.errors import UserError  # noqa: E402
from rental_checker.facts import ContractFacts  # noqa: E402
from rental_checker.masking import mask  # noqa: E402
from rental_checker.model import Landlord, Lease  # noqa: E402
from rental_checker.rules import check_all  # noqa: E402
from rental_checker.verify import quote_in_contract, verify  # noqa: E402

PROBLEMS = {"conflict", "check", "missing"}
AI_RULES = ("R1", "R2")  # the other rules read the text without AI and have their own tests
NOT_FOUND = {
    "deposit": {"status": "not_found", "amount_pln": None, "months_of_rent": None, "quote": None},
    "rent": {"status": "not_found", "amount_pln": None, "includes_other_charges": "unclear", "quote": None},
    "deposit_return": {"status": "not_found", "refund": "unclear", "deadline_number": None, "deadline_unit": None,
                       "starts_from": "not_stated", "quote": None},
    "deductions": {"status": "not_found", "scope": None, "quote": None},
    "indexation": {"status": "not_found", "excluded": None, "quote": None},
}


def load(name: str) -> list[dict]:
    data = (HERE / f"{name}.json").read_bytes()
    if name == "locked" and hashlib.sha256(data).hexdigest() != (HERE / "locked.sha256").read_text().split()[0]:
        raise SystemExit("locked.json has changed since it was locked. Its results would mean nothing.")
    return json.loads(data)


def contract_text(case: dict) -> str:
    """The text as the AI gets it: lines broken as in a PDF, personal data masked."""
    if "text" in case:  # a public template
        return mask(case["text"]).text
    frame = (HERE / "frames" / f"{case['frame']}.txt").read_text()
    lines = frame.replace("{clauses}", "\n".join(case["clauses"])).splitlines()
    return mask("\n".join(textwrap.fill(line, 92, break_on_hyphens=False) for line in lines)).text


def expected_facts(case: dict) -> ContractFacts:
    """The perfect answer. In the file, "quote" is the number of the clause to quote."""
    facts = {}
    for name, blank in NOT_FOUND.items():
        given = case["facts"].get(name)
        facts[name] = blank | {"status": "stated"} | given | {"quote": case["clauses"][given["quote"]]} if given else blank
    return ContractFacts(**facts)


def findings(facts: ContractFacts, case: dict, text: str) -> dict[str, str]:
    found = check_all(verify(facts, text), text, Lease(case["lease"]), Landlord(case["landlord"]))
    return {f.rule_id: f.status.value for f in found if f.rule_id.startswith(AI_RULES)}


def grade(facts: ContractFacts, case: dict) -> dict:
    text, want = contract_text(case), case["findings"]
    got, right = findings(facts, case, text), expected_facts(case).model_dump()
    given = facts.model_dump()
    return {
        "id": case["id"], "all_right": got == want, "want": want, "got": got,
        "called_fine": [r for r, s in want.items() if s in PROBLEMS and got.get(r, "no_problem") == "no_problem"],
        "could_not_tell": [r for r, s in want.items() if s in PROBLEMS and got.get(r) == "unknown"],
        "false_alarms": [r for r, s in got.items() if s in PROBLEMS and want.get(r, "no_problem") not in PROBLEMS],
        "wrong_facts": [f"{part}.{field}" for part in right for field in right[part]
                        if field not in ("quote", "status") and right[part]["status"] == "stated"
                        and given[part][field] != right[part][field]],
        "invented_quotes": [part for part in given if given[part]["quote"] and given[part]["status"] == "stated"
                            and not quote_in_contract(given[part]["quote"], text)],
    }


def report(grades: list[dict], failed: int = 0) -> str:
    total = len(grades) + failed
    count = lambda key: sum(len(g[key]) for g in grades)  # noqa: E731
    planted = sum(s in PROBLEMS for g in grades for s in g["want"].values())
    return "\n".join([
        f"Leases with every finding right, nothing extra: {sum(g['all_right'] for g in grades)} of {total}",
        f"Planted problems called fine (dangerous):       {count('called_fine')} of {planted}",
        f"Planted problems \"could not determine\":         {count('could_not_tell')} of {planted}",
        f"False alarms:                                   {count('false_alarms')}",
        f"Wrong facts from the AI:                        {count('wrong_facts')}",
        f"Quotes from the AI not in the lease (rejected): {count('invented_quotes')}",
        f"No usable answer:                               {failed}",
    ])


def main() -> None:
    from rental_checker.extractor import ClaudeExtractor
    from rental_checker.local_model import LocalExtractor

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ai", choices=["local", "claude"], required=True, help="claude costs money")
    parser.add_argument("--model", help="for example SpeakLeash/bielik-4.5b-v3.0-instruct:Q8_0")
    parser.add_argument("--locked", action="store_true", help="use the final test set; the run is logged")
    args = parser.parse_args()

    name = "locked" if args.locked else "dev"
    if args.locked:
        import public
        cases = load(name) + public.cases()
    else:
        cases = load(name)
    reader = {"local": LocalExtractor, "claude": ClaudeExtractor}[args.ai](args.model)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    if args.locked:  # logged before the run, so a run that is stopped halfway still counts as a look
        with open(HERE / "locked_runs.log", "a") as log:
            log.write(f"{stamp}  {reader.model}\n")
    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    out = runs / f"{stamp.replace(':', '').replace(' ', '_')}_{name}_{reader.model.replace('/', '_').replace(':', '_')}.jsonl"

    grades, failed = [], 0
    for case in cases:
        start = time.time()
        try:
            facts = reader.extract(contract_text(case))
        except UserError as error:
            failed += 1
            print(f"{case['id']}  no answer: {error}", flush=True)
            continue
        result = grade(facts, case)
        grades.append(result)
        with open(out, "a") as file:
            file.write(json.dumps(result | {"answer": facts.model_dump()}, ensure_ascii=False) + "\n")
        # On the final test, details would tempt us to tune on it, so only the totals are shown.
        detail = "" if args.locked or result["all_right"] else f"  want {result['want']}  got {result['got']}"
        verdict = "" if args.locked else "right" if result["all_right"] else "WRONG"
        print(f"{case['id']}  {time.time() - start:3.0f}s  {verdict}{detail}", flush=True)
    print(f"\n{reader.model}, {name} set\n{report(grades, failed)}")


if __name__ == "__main__":
    main()
