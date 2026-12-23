"""Grades the graders: is the answer key right, and does the scoring notice each kind of mistake?"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "evaluation"))

import public  # noqa: E402
import score  # noqa: E402

DEV, LOCKED = score.load("dev"), score.load("locked")


@pytest.mark.parametrize("case", DEV + LOCKED, ids=lambda c: c["id"])
def test_perfect_reading_gives_the_expected_findings(case):
    """If this fails, either the answer key or our own code is wrong. No AI is involved."""
    result = score.grade(score.expected_facts(case), case)
    assert result["got"] == case["findings"]
    assert not result["wrong_facts"] and not result["invented_quotes"]


@pytest.mark.skipif(not public.downloaded(), reason="run: python evaluation/public.py")
def test_perfect_reading_of_the_public_templates():
    for case in public.cases():
        result = score.grade(score.expected_facts(case), case)
        assert result["all_right"] and not result["invented_quotes"], result


def changed(case_id, part, **values):
    case = next(c for c in DEV if c["id"] == case_id)
    facts = score.expected_facts(case).model_dump()
    facts[part] |= values
    return score.grade(score.ContractFacts(**facts), case)


def test_scoring_notices_a_problem_called_fine():
    result = changed("d15", "deposit_return", starts_from="vacating", quote="Kaucja za mieszkanie zostanie zwrócona w ciągu 10 dni")
    assert result["could_not_tell"] == ["R2"] and not result["all_right"]
    result = changed("d09", "deductions", scope="owed_by_tenant")
    assert result["called_fine"] == ["R2-deductions"] and result["wrong_facts"] == ["deductions.scope"]


def test_scoring_notices_a_false_alarm():
    assert changed("d01", "deposit_return", starts_from="contract_end")["false_alarms"] == ["R2"]


def test_scoring_notices_an_invented_quote():
    result = changed("d01", "deposit", quote="Kaucja wynosi 5.600,- zł i jest płatna gotówką.")
    assert result["invented_quotes"] == ["deposit"] and result["got"]["R1"] == "unknown"


def test_changed_final_test_is_refused(tmp_path, monkeypatch):
    (tmp_path / "locked.json").write_text("[]")
    (tmp_path / "locked.sha256").write_text((score.HERE / "locked.sha256").read_text())
    monkeypatch.setattr(score, "HERE", tmp_path)
    with pytest.raises(SystemExit):
        score.load("locked")
