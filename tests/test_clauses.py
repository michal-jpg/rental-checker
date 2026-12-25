"""Is the sketchy-clause test set sound, and does its scoring notice both kinds of mistake?"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "evaluation"))

import clauses  # noqa: E402

DEV, LOCKED = clauses.load("dev"), clauses.load("locked")


def test_every_type_has_as_many_fair_lookalikes_as_sketchy_clauses():
    for group in (DEV, LOCKED):
        assert set(Counter((c["type"], c["sketchy"]) for c in group).values()) == {4}
        assert {c["type"] for c in group} == set(clauses.TYPES) == set(clauses.RULES)


def test_highlights_are_exact_words_from_the_clause():
    for c in DEV + LOCKED:
        assert (c["highlight"] in c["text"]) if c["sketchy"] else c["highlight"] is None, c


def test_no_clause_is_used_twice():
    assert len({c["text"].lower() for c in DEV + LOCKED}) == len(DEV + LOCKED)


def test_scoring_punishes_flagging_everything_and_flagging_nothing():
    everything = clauses.score(lambda text: "fixed_charge", DEV)
    assert (everything["found"], everything["right_type"], everything["false_alarms"]) == (20, 4, 20)
    nothing = clauses.score(lambda text: None, DEV)
    assert (nothing["found"], nothing["false_alarms"]) == (0, 0)


def test_changed_final_clauses_are_refused(tmp_path, monkeypatch):
    (tmp_path / "clauses_locked.json").write_text("[]")
    (tmp_path / "clauses_locked.sha256").write_text((clauses.HERE / "clauses_locked.sha256").read_text())
    monkeypatch.setattr(clauses, "HERE", tmp_path)
    with pytest.raises(SystemExit):
        clauses.load("locked")


def test_court_clauses_name_their_ruling_and_have_both_labels():
    rows = json.loads((ROOT / "evaluation" / "court_clauses.json").read_text())
    assert len({r["text"] for r in rows}) == len(rows) == 27
    for r in rows:
        assert r["court"].startswith("SAOS ") and r["case"] and r["topic"] in clauses.TYPES, r["id"]
        assert {r["owner_label"], r["definition_label"]} <= {"suspicious", "fair", "unsure"}, r["id"]


def test_validation_and_sealed_rulings_never_overlap():
    """A ruling used to choose between ideas must not also give the final score."""
    read = lambda name: json.loads((ROOT / "evaluation" / f"{name}.json").read_text())  # noqa: E731
    valid, first, sealed = read("court_valid"), read("court_sealed"), read("court_sealed_2")
    owner = {int(r["court"].split()[-1]) for r in read("court_clauses")}
    sides = [owner, *({c["ruling"] for c in side} for side in (valid, first, sealed))]
    assert len(set().union(*sides)) == sum(map(len, sides))
    for c in valid + first + sealed:
        assert c["sketchy"] == (c["type"] is not None) and c["type"] in (None, *clauses.TYPES), c["id"]


def test_the_sealed_rulings_are_unchanged():
    data = (ROOT / "evaluation" / "court_sealed_2.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == (ROOT / "evaluation" / "court_sealed_2.sha256").read_text().split()[0]


def test_public_leases_keep_every_author_on_one_side():
    sources = json.loads((ROOT / "evaluation" / "leases_sources.json").read_text())
    learn, check = ({s["author"] for s in sources[side].values()} for side in ("learn", "check"))
    assert not learn & check
    for label in json.loads((ROOT / "evaluation" / "leases_labels.json").read_text()).values():
        assert label is None or (label[0] in clauses.TYPES and 0 <= label[1] < label[2])
