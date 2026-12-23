from decimal import Decimal as D

import pytest

from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.deposit import check_deposit
from rental_checker.verify import VerifiedFacts

STD, OKA, INS, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE
OK, CHECK, CONFLICT, UNKNOWN = Status.NO_PROBLEM, Status.CHECK, Status.CONFLICT, Status.UNKNOWN


def facts(deposit=None, rent=None, months=None, **kw):
    return VerifiedFacts(
        deposit=None if deposit is None else D(str(deposit)),
        rent=None if rent is None else D(str(rent)),
        deposit_months=None if months is None else D(str(months)),
        **kw,
    )


def status(f, lease, landlord=Landlord.UNSURE):
    return check_deposit(f, lease, landlord).status


@pytest.mark.parametrize("deposit, standard, special, unsure", [
    (2000, OK, OK, OK),
    (11999.99, OK, OK, OK),
    (12000, OK, OK, OK),                    # exactly 6x is allowed
    (12000.01, OK, CONFLICT, CHECK),
    (23999.99, OK, CONFLICT, CHECK),
    (24000, OK, CONFLICT, CHECK),           # exactly 12x is allowed in a standard lease
    (24000.01, CONFLICT, CONFLICT, CONFLICT),
])
def test_limits_at_the_edges(deposit, standard, special, unsure):
    f = facts(deposit, 2000)
    assert status(f, STD) == standard
    assert status(f, OKA) == special
    assert status(f, INS) == special
    assert status(f, UNSURE) == unsure


def test_edge_is_exact_when_the_division_is_not():
    # 6 x 1033.33 = 6199.98. Dividing first could round this either way.
    assert status(facts(6199.98, 1033.33), OKA) == OK
    assert status(facts(6199.99, 1033.33), OKA) == CONFLICT


@pytest.mark.parametrize("f", [
    facts(None, 2000), facts(8000, None), facts(None, None), facts(8000, 0),
    facts(8000, 2000, rent_is_combined=True),
])
def test_missing_or_unusable_facts_are_unknown(f):
    assert status(f, STD) == UNKNOWN


def test_deposit_given_only_as_a_multiple_needs_no_rent():
    assert status(facts(months=6), OKA) == OK
    assert status(facts(months=7), OKA) == CONFLICT


def test_multiple_that_contradicts_the_amount_is_unknown():
    assert status(facts(16000, 2000, months=2), OKA) == UNKNOWN


@pytest.mark.parametrize("lease, article, page", [
    (STD, "art. 6 ust. 1", 4), (OKA, "art. 19a ust. 4", 12), (INS, "art. 19f ust. 5", 13),
])
def test_citation_matches_the_lease_type(lease, article, page):
    [source] = check_deposit(facts(50000, 2000), lease, Landlord.UNSURE).sources
    assert source.article == article
    assert source.url == f"https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page={page}"
    assert source.checked_on and source.review_status == "not reviewed by a lawyer"


def test_unsure_lease_cites_every_limit_it_relies_on():
    articles = [s.article for s in check_deposit(facts(16000, 2000), UNSURE, Landlord.UNSURE).sources]
    assert articles == ["art. 6 ust. 1", "art. 19a ust. 4", "art. 19f ust. 5"]


@pytest.mark.parametrize("lease, landlord", [
    (OKA, Landlord.BUSINESS), (INS, Landlord.NOT_BUSINESS),
])
def test_landlord_who_does_not_fit_the_lease_type_lowers_certainty(lease, landlord):
    finding = check_deposit(facts(16000, 2000), lease, landlord)
    assert finding.status == CHECK
    assert "nie pasuje" in finding.explanation


def test_problems_come_with_a_question_and_clean_results_do_not():
    assert check_deposit(facts(16000, 2000), OKA, Landlord.UNSURE).question
    assert check_deposit(facts(4000, 2000), OKA, Landlord.UNSURE).question is None


@pytest.mark.parametrize("deposit, wording", [
    (16000, "to 8-krotność"), (12000.01, "ponad 6-krotność"), (11999.99, "prawie 6-krotność"), (3000, "to 1,5-krotność"),
    (20000, "to 10-krotność"),
])
def test_explanation_never_rounds_away_a_small_excess(deposit, wording):
    assert wording in check_deposit(facts(deposit, 2000), OKA, Landlord.UNSURE).explanation
