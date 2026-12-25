"""Are the practice clauses varied, balanced and correctly marked, and do they keep clear of the test clauses?"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "training"), str(ROOT / "evaluation")]

import clause_dry  # noqa: E402
import clause_extra  # noqa: E402
import clause_formal  # noqa: E402
import clause_law  # noqa: E402
import clause_long  # noqa: E402
import clause_pairs  # noqa: E402
import clause_phrases  # noqa: E402
import clauses as exam  # noqa: E402
import generate_clauses  # noqa: E402

SHARED_WORDS_ALLOWED = 4  # clauses are short, so five shared words in a row is already copying
PLAIN = generate_clauses.PLAIN


@pytest.fixture(scope="module")
def practice():
    return {split: generate_clauses.clauses(split, copies) for split, copies in generate_clauses.COPIES.items()}


def words(text: str) -> list[str]:
    return re.findall(r"#|[a-z]+", re.sub(r"\d[\d .,]*", " # ", text.translate(PLAIN).lower()))


def runs(text: str) -> set[tuple]:
    w, n = words(text), SHARED_WORDS_ALLOWED + 1
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def stems(text: str) -> set[str]:
    return {w[:5] for w in words(text) if len(w) > 3 and w[:5] not in {"najem", "lokat", "wynaj", "wlasc"}}


def test_marks_are_whole_words_inside_sketchy_clauses(practice):
    for c in practice["train"] + practice["valid"]:
        assert not set("«»{}") & set(c["text"]), c
        if c["type"] is None:
            assert c["start"] is None and c["end"] is None, c
            continue
        marked, before, after = c["text"][c["start"]:c["end"]], c["text"][:c["start"]], c["text"][c["end"]:]
        assert len(marked) >= 8 and marked == marked.strip(), c
        assert not before[-1:].isalnum() and not after[:1].isalnum(), c


def test_every_template_is_marked_once_or_not_at_all():
    for kind, block in [*clause_phrases.SKETCHY.items(), *clause_pairs.SKETCHY.items(), *clause_formal.SKETCHY.items(),
                        *clause_law.SKETCHY.items(), *clause_extra.SKETCHY.items(), *clause_long.SKETCHY.items(), *clause_dry.SKETCHY.items()]:
        for line in clause_phrases.lines(block):
            assert line.count("«") == line.count("»") == 1, (kind, line)
    for block in [*clause_phrases.FAIR.values(), *clause_pairs.FAIR.values(), *clause_formal.FAIR.values(),
                  *clause_law.FAIR.values(), *clause_extra.FAIR.values(), *clause_long.FAIR.values(), *clause_dry.FAIR.values(), clause_phrases.OTHER]:
        assert "«" not in block and "»" not in block


def test_sketchy_and_fair_are_balanced_in_every_type(practice):
    for rows in practice.values():
        count = Counter((c["topic"], c["type"] is not None) for c in rows)
        for kind in exam.TYPES:
            assert 0.6 < count[kind, True] / count[kind, False] < 1.7, (kind, count)


def test_length_does_not_give_the_answer_away(practice):
    mean = lambda rows: sum(len(c["text"]) for c in rows) / len(rows)  # noqa: E731
    sketchy = [c for c in practice["train"] if c["type"]]
    fair = [c for c in practice["train"] if not c["type"]]
    assert 0.8 < mean(sketchy) / mean(fair) < 1.25


def test_validation_uses_wordings_never_practised(practice):
    assert not {c["wording"] for c in practice["train"]} & {c["wording"] for c in practice["valid"]}
    templates = [line for block in [*clause_phrases.SKETCHY.values(), *clause_phrases.FAIR.values(), clause_phrases.OTHER,
                                       *clause_pairs.SKETCHY.values(), *clause_pairs.FAIR.values(),
                                       *clause_formal.SKETCHY.values(), *clause_formal.FAIR.values(),
                                       *clause_law.SKETCHY.values(), *clause_law.FAIR.values(),
                                       *clause_extra.SKETCHY.values(), *clause_extra.FAIR.values(),
                                       *clause_long.SKETCHY.values(), *clause_long.FAIR.values(),
                                       *clause_dry.SKETCHY.values(), *clause_dry.FAIR.values()]
                 for line in clause_phrases.lines(block)]
    assert len(set(templates)) == len(templates)


def test_small_words_do_not_give_the_answer_away_in_the_added_wordings():
    for blocks in ((clause_pairs.SKETCHY, clause_pairs.FAIR), (clause_formal.SKETCHY, clause_formal.FAIR)):
        check_small_words(*blocks)


def check_small_words(sketchy_blocks, fair_blocks):
    for word in ("nie", "bez", "tylko"):
        sketchy, fair = (sum(bool(re.search(rf"\b{word}\b", line.lower())) for block in blocks.values() for line in clause_phrases.lines(block))
                         for blocks in (sketchy_blocks, fair_blocks))
        assert 0.6 < sketchy / fair < 1.7, (word, sketchy, fair)


def test_practice_clauses_do_not_copy_the_test_clauses(practice):
    tests = [c["text"] for c in exam.load("dev") + exam.load("locked")]
    assert_no_copies([c for c in practice["train"] if not re.search("-(formal|law|extra|long|dry)-", c["wording"])] + practice["valid"], tests)


def test_formal_law_and_extra_wordings_come_in_pairs():
    for source in (clause_formal, clause_law, clause_extra, clause_long, clause_dry):
        assert source.SKETCHY.keys() == source.FAIR.keys()
        for kind in source.SKETCHY:
            assert len(clause_phrases.lines(source.SKETCHY[kind])) == len(clause_phrases.lines(source.FAIR[kind])), (source.__name__, kind)


def test_formal_wordings_do_not_copy_any_check(practice):
    """Long clauses share stock phrases ("w terminie 7 dni od"), so copying here means six words in a row, or nine for wording taken from the law."""
    def six(text):
        w = words(text)
        return {tuple(w[i:i + 6]) for i in range(len(w) - 5)}
    def nine(text):
        w = words(text)
        return {tuple(w[i:i + 9]) for i in range(len(w) - 8)}
    court = [c for name in ("court_valid", "court_sealed", "court_sealed_2", "court_clauses") for c in json.loads((exam.HERE / f"{name}.json").read_text())]
    seen = set().union(*(six(c["text"]) for c in exam.load("dev") + exam.load("locked") + exam.load("formal") + practice["valid"]))
    seen_nine = set().union(*(nine(c["text"]) for c in exam.load("dev") + exam.load("locked") + exam.load("formal") + practice["valid"] + court))
    for c in practice["train"]:
        # The law's own stock phrases run to 8 words. README says how many there are and that they change no result.
        if re.search("-(law|extra|long|dry)-", c["wording"]):
            assert not nine(c["text"]) & seen_nine, c["text"]
        if "-formal-" in c["wording"]:
            assert not six(c["text"]) & seen, c["text"]


def test_added_wordings_do_not_copy_the_validation_wordings(practice):
    assert_no_copies([c for c in practice["train"] if "-more-" in c["wording"]], [c["text"] for c in practice["valid"]])


def assert_no_copies(clauses, tests):
    copied, similar = Counter(), {}
    test_runs, test_stems = {r: t for t in tests for r in runs(t)}, [(t, stems(t)) for t in tests]
    for c in clauses:
        for run in runs(c["text"]) & test_runs.keys():
            copied[" ".join(run), c["wording"]] += 1
        mine = stems(c["text"])
        for text, theirs in test_stems:
            if len(mine & theirs) >= 3 and len(mine & theirs) / min(len(mine), len(theirs)) > 0.6:
                similar[c["wording"]] = (c["text"], text)
    assert not copied and not similar, "\n".join([*map(str, copied.items()), *(f"{k}: {v}" for k, v in similar.items())])
