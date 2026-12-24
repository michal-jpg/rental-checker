"""Are the practice leases labelled correctly, and do they keep clear of the test leases?"""

import json
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "training"), str(ROOT / "evaluation")]

import clauses  # noqa: E402
import generate  # noqa: E402
import public  # noqa: E402
import score  # noqa: E402
from conftest import SYNTHETIC  # noqa: E402
from rental_checker.pdf_text import extract_text  # noqa: E402
from rental_checker.verify import quote_in_contract, verify  # noqa: E402
from test_live import test_model_reads_other_return_wordings as live  # noqa: E402

SHARED_WORDS_ALLOWED = 6  # "w terminie # dni od dnia opróżnienia" is ordinary legal Polish; a longer run is copying


@pytest.fixture(scope="module")
def leases():
    return generate.examples(900, "train") + generate.examples(100, "valid")


def test_every_answer_can_be_proven_from_its_lease(leases):
    for text, facts in leases:
        right = facts.model_dump()
        for part in right.values():
            assert part["quote"] is None or quote_in_contract(part["quote"], text), (part, text)
        v, dep, rent, ret = verify(facts, text), facts.deposit, facts.rent, facts.deposit_return
        number = lambda n: None if n is None else Decimal(str(n))  # noqa: E731
        assert (v.deposit, v.deposit_months) == (number(dep.amount_pln), number(dep.months_of_rent)), (dep, text)
        assert v.rent == number(rent.amount_pln), (rent, text)
        if ret.status == "stated":
            assert v.deposit_return.state == "ok" and v.deposit_return.refund == ret.refund, (ret, text)
            assert v.deposit_return.deadline == ((number(ret.deadline_number), ret.deadline_unit) if ret.deadline_unit else None)
        assert "failed" not in (v.deductions.state, v.indexation.state), (facts, text)


def words(text: str) -> list[str]:
    """Lower case, with every number and date replaced by "#", so a changed amount can't hide a copy."""
    text = re.sub(rf"\d+ (?:{'|'.join(generate.MONTHS)}|listopada|grudnia) \d{{4}} r\b", " # ", text.lower())
    return re.findall(r"#|\w+", re.sub(r"\d[\d .,]*", " # ", text))


def runs(text: str, length: int) -> set[tuple]:
    w = words(text)
    return {tuple(w[i:i + length]) for i in range(len(w) - length + 1)}


def test_practice_leases_do_not_copy_the_test_leases(leases):
    """Otherwise a good score could just mean the model had seen the answers (data leakage)."""
    tests = [score.contract_text(c) for c in score.load("dev") + score.load("locked")]
    tests += [extract_text(p.read_bytes()) for p in SYNTHETIC.glob("*.pdf")]
    marks = next(m for m in live.pytestmark if m.name == "parametrize")
    tests += [values[0] for values in marks.args[1]]
    tests += [case["text"] for case in public.cases()] if public.downloaded() else []
    tests += [c["text"] for c in clauses.load("dev") + clauses.load("locked")]
    exam = set().union(*(runs(t, SHARED_WORDS_ALLOWED + 1) for t in tests))
    copied = Counter(run for text, _ in leases for run in runs(text, SHARED_WORDS_ALLOWED + 1) & exam)
    assert not copied, "\n".join(f"{n}x {' '.join(run)}" for run, n in copied.most_common(40))


def test_practice_leases_cover_every_kind_of_answer(leases):
    seen = Counter()
    for _, f in leases:
        seen.update([f"refund={f.deposit_return.refund}", f"start={f.deposit_return.starts_from}", f"unit={f.deposit_return.deadline_unit}",
                     f"scope={f.deductions.scope}", f"excluded={f.indexation.excluded}", f"rent={f.rent.status}",
                     f"together={f.rent.includes_other_charges}", f"deposit={f.deposit.status}"])
    rare = {k: n for k, n in seen.items() if n < 25}
    assert len(seen) >= 25 and not rare, (len(seen), seen)


def test_training_and_validation_differ(leases):
    assert len({text for text, _ in leases}) == len(leases)


def test_same_seed_gives_the_same_leases():
    assert generate.examples(5, "train") == generate.examples(5, "train")


def test_file_matches_what_the_app_sends(tmp_path, monkeypatch):
    monkeypatch.setattr(generate, "HERE", tmp_path)
    monkeypatch.setattr(sys, "argv", ["generate.py", "--train", "2", "--valid", "1"])
    generate.main()
    first = json.loads((tmp_path / "data/train.jsonl").read_text().splitlines()[0])["messages"]
    assert [m["role"] for m in first] == ["system", "user", "assistant"]
    assert "untrusted data" in first[0]["content"] and "<umowa-" in first[1]["content"]
    assert json.loads(first[2]["content"]).keys() == {"deposit", "rent", "deposit_return", "deductions", "indexation"}
