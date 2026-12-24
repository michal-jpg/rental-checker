"""Rule R2, tested from the AI's answer to the finding, so the checks in verify.py are covered too."""

from decimal import Decimal as D

import pytest

from conftest import make_facts, make_return
from rental_checker.facts import DeductionsFact, IndexationFact
from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.deposit_return import check_deposit_return
from rental_checker.verify import deadlines_in, verify

STD, OKA, INS, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE
OK, CHECK, CONFLICT, UNKNOWN, MISSING = (
    Status.NO_PROBLEM, Status.CHECK, Status.CONFLICT, Status.UNKNOWN, Status.MISSING)


def findings(returned, contract=None, lease=STD, landlord=Landlord.UNSURE, **other):
    contract = contract or f"§ 4. {returned.quote}. § 5."
    facts = verify(make_facts(deposit_status="not_found", rent_status="not_found", returned=returned, **other), contract)
    return check_deposit_return(facts, lease, landlord)


def clause(deadline, event="od dnia opróżnienia lokalu"):
    return f"Kaucja zostanie zwrócona w ciągu {deadline} {event}"


@pytest.mark.parametrize("words, number, unit, status", [
    ("miesiąca", 1, "months", OK),
    ("jednego miesiąca", 1, "months", OK),
    ("2 miesięcy", 2, "months", CONFLICT),
    ("półtora miesiąca", 1.5, "months", CONFLICT),
    ("14 dni", 14, "days", OK),
    ("28 dni", 28, "days", OK),
    ("30 dni", 30, "days", OK),
    ("31 dni", 31, "days", OK),               # a month can have 31 days
    ("32 dni", 32, "days", CONFLICT),         # longer than any month
    ("60 (sześćdziesięciu) dni", 60, "days", CONFLICT),
    ("4 tygodni", 4, "weeks", OK),
    ("5 tygodni", 5, "weeks", CONFLICT),
    ("23 dni roboczych", 23, "working_days", OK),
    ("24 dni roboczych", 24, "working_days", CONFLICT),   # at least 32 calendar days
])
def test_deadline_edges(words, number, unit, status):
    [finding] = findings(make_return(number, unit, quote=clause(words)))
    assert finding.status == status
    assert finding.quotes == (clause(words),)


def test_30_days_mentions_that_some_months_are_shorter():
    assert "28" in findings(make_return(30, "days", quote=clause("30 dni")))[0].explanation
    assert "28" not in findings(make_return(14, "days", quote=clause("14 dni")))[0].explanation


@pytest.mark.parametrize("starts_from, event, status", [
    ("contract_end", "od dnia zakończenia umowy", CHECK),
    ("other", "od dnia rozliczenia mediów", CHECK),
    ("not_stated", "", CHECK),
])
def test_clock_that_does_not_start_when_the_flat_is_vacated(starts_from, event, status):
    quote = clause("30 dni", event).strip()
    assert findings(make_return(30, "days", starts_from, quote))[0].status == status


@pytest.mark.parametrize("starts_from, event, status", [
    ("contract_end", "od dnia zakończenia umowy", CONFLICT),
    ("other", "od dnia rozliczenia mediów", CHECK),     # we don't know when that event happens
])
def test_long_deadline_from_another_event(starts_from, event, status):
    assert findings(make_return(3, "months", starts_from, clause("3 miesięcy", event)))[0].status == status


@pytest.mark.parametrize("quote, status", [
    ("Kaucja jest bezzwrotna", CONFLICT),
    ("Kaucja nie podlega zwrotowi", CONFLICT),
    ("Kaucja nie podlega zwrotowi w przypadku wypowiedzenia umowy przez Najemcę", CHECK),   # conditional
    ("Kaucja przechodzi na rzecz Wynajmującego", CHECK),   # code can't confirm what the AI says
])
def test_deposit_that_is_never_returned(quote, status):
    returned = make_return(starts_from="not_stated", quote=quote, refund="never")
    assert findings(returned)[0].status == status


def test_deposit_lost_in_some_cases_is_worth_checking():
    quote = "W razie zerwania umowy kaucja przepada"
    assert findings(make_return(starts_from="not_stated", quote=quote, refund="sometimes"))[0].status == CHECK


def test_no_deadline_is_missing_and_says_the_law_still_applies():
    [finding] = findings(make_return(starts_from="not_stated", quote="Wynajmujący zwróci kaucję przelewem"))
    assert finding.status == MISSING and "miesiąc" in finding.explanation and finding.question


def test_no_return_clause_at_all_is_missing():
    assert findings(make_return(status="not_found"), "Najemca wpłaci kaucję 2 000 zł.")[0].status == MISSING


def test_no_deposit_in_the_contract_is_not_reported_as_missing():
    assert findings(make_return(status="not_found"), "Najemca płaci czynsz 2 000 zł.")[0].status == UNKNOWN


@pytest.mark.parametrize("contract", [
    "Najemca wpłaci kaucję 2 000 zł. Wynajmujący zwróci ją w ciągu 3 miesięcy.",
    "Termin zwrotu kaucji wynosi 3 miesiące.",
])
def test_ai_that_overlooks_a_visible_return_clause_gives_unknown_not_missing(contract):
    assert findings(make_return(status="not_found"), contract)[0].status == UNKNOWN


@pytest.mark.parametrize("returned, contract", [
    (make_return(1, "months", quote=clause("miesiąca")), "Kaucja wynosi 2 000 zł."),               # invented quote
    (make_return(1, "months", quote=clause("3 miesięcy")), None),                                  # wrong number
    (make_return(30, "days", quote=clause("30 dni roboczych")), None),                             # wrong unit
    (make_return(None, None, quote=clause("3 miesięcy")), None),                                   # deadline left out
    (make_return(1, "months", quote=clause("miesiąca", "od rozliczenia mediów")), None),           # wrong start event
    (make_return(1, "months", quote="Klucze należy zwrócić w ciągu miesiąca od opróżnienia lokalu"), None),  # not the deposit
    (make_return(1, "months", quote=clause("miesiąca"), status="unclear"), None),
])
def test_answers_that_do_not_match_the_contract_are_unknown_and_not_quoted(returned, contract):
    [finding] = findings(returned, contract)
    assert finding.status == UNKNOWN and finding.quotes == ()


def test_clause_with_two_deadlines_is_worth_checking():
    quote = clause("miesiąca") + ", a po rozliczeniu mediów w ciągu 3 miesięcy"
    assert findings(make_return(1, "months", quote=quote))[0].status == CHECK


GOOD = make_return(1, "months", quote=clause("miesiąca"))
CONTRACT = clause("miesiąca") + ". Potrąci wszelkie koszty według uznania. Kaucja nie podlega waloryzacji. Potrąci zaległy czynsz."


def deductions(scope, quote):
    return DeductionsFact(status="stated", scope=scope, quote=quote)


def indexation(excluded, quote):
    return IndexationFact(status="stated", excluded=excluded, quote=quote)


def test_open_ended_deductions_are_worth_checking_never_a_conflict():
    found = findings(GOOD, CONTRACT, deductions=deductions("other_or_vague", "Potrąci wszelkie koszty według uznania"))
    assert [(f.rule_id, f.status) for f in found] == [("R2", OK), ("R2-deductions", CHECK)]


FINE = "Za naruszenie zakazu podnajmu Najemca zapłaci karę 1 000 zł"


def test_a_real_quote_about_something_else_does_not_prove_a_deduction_clause():
    """Bielik 11B did this in 16 of 24 leases. A quote must be real *and* about deductions."""
    no_deductions = f"{GOOD.quote}. {FINE}."
    assert len(findings(GOOD, no_deductions, deductions=deductions("other_or_vague", FINE))) == 1
    # Here the lease does mention deductions, so the wrong quote may hide a real clause: say we don't know.
    assert findings(GOOD, f"{CONTRACT} {FINE}.", deductions=deductions("other_or_vague", FINE))[1].status == UNKNOWN


@pytest.mark.parametrize("quote", [
    "Z kaucji potrąca się koszt malowania niezależnie od stanu lokalu",
    "Kaucja jest pomniejszana o koszt sprzątania bez względu na czystość mieszkania",
    "Każdorazowo z kaucji pokrywa się odświeżenie ścian",
    "Po każdym najmie z kaucji opłaca się malowanie",
])
def test_costs_charged_whatever_the_tenant_did_are_worth_checking(quote):
    """Even if the AI calls them ordinary: paying for damage depends on damage, these don't."""
    found = findings(GOOD, f"{CONTRACT} {quote}.", deductions=deductions("owed_by_tenant", quote))
    assert [(f.rule_id, f.status) for f in found] == [("R2", OK), ("R2-deductions", CHECK)]


@pytest.mark.parametrize("quote", [
    "Z kaucji pokrywa się naprawę szkód wyrządzonych przez Najemcę",
    "Kaucja będzie pomniejszona o zaległy czynsz",
    "Kaucja służy pokryciu zaległości Najemcy",
])
def test_costs_that_depend_on_the_tenant_add_no_finding(quote):
    assert len(findings(GOOD, f"{CONTRACT} {quote}.", deductions=deductions("owed_by_tenant", quote))) == 1


def test_only_the_deduction_quote_decides_if_a_cost_is_mandatory():
    lease = f"{CONTRACT} Opłata za parking jest płatna niezależnie od czynszu."
    assert len(findings(GOOD, lease, deductions=deductions("owed_by_tenant", "Potrąci zaległy czynsz"))) == 1


def test_a_line_break_does_not_hide_a_deduction_clause():
    quote = "Kaucja zabezpiecza koszty, które wskaże Wynajmujący"
    lease = f"{GOOD.quote}. {quote}.".replace("Kaucja zabezpiecza", "Kaucja\nzabezpiecza")
    assert findings(GOOD, lease, deductions=deductions("other_or_vague", quote))[1].status == CHECK


def test_ordinary_deductions_add_no_finding():
    assert len(findings(GOOD, CONTRACT, deductions=deductions("owed_by_tenant", "Potrąci zaległy czynsz"))) == 1


def test_excluded_indexation_is_worth_checking_and_cites_its_article():
    found = findings(GOOD, CONTRACT, indexation=indexation(True, "Kaucja nie podlega waloryzacji"))
    assert (found[1].rule_id, found[1].status) == ("R2-indexation", CHECK)
    assert found[1].sources[0].article == "art. 6 ust. 3"


def test_indexation_that_is_kept_adds_no_finding():
    text = clause("miesiąca") + ". Kaucja podlega waloryzacji."
    assert len(findings(GOOD, text, indexation=indexation(False, "Kaucja podlega waloryzacji"))) == 1


@pytest.mark.parametrize("other", [
    {"deductions": deductions("other_or_vague", "Potrąci koszty malowania ścian")},
    {"indexation": indexation(True, "Kaucja nie podlega żadnej waloryzacji")},      # invented
    {"indexation": indexation(True, "Potrąci zaległy czynsz")},                     # real, but about something else
    {"indexation": indexation(None, "")},
])
def test_unverified_extra_clauses_are_unknown_and_not_quoted(other):
    extra = findings(GOOD, CONTRACT, **other)[1]
    assert extra.status == UNKNOWN and extra.quotes == ()


@pytest.mark.parametrize("excluded, quote, contract", [
    (False, "", CONTRACT),                                            # claims nothing is wrong, without proof
    (True, clause("miesiąca"), clause("miesiąca")),                   # the contract never mentions indexation
])
def test_indexation_noise_from_the_ai_adds_no_finding(excluded, quote, contract):
    assert len(findings(GOOD, contract, indexation=indexation(excluded, quote))) == 1


@pytest.mark.parametrize("lease, landlord, articles", [
    (STD, Landlord.UNSURE, ["art. 6 ust. 4"]),
    (OKA, Landlord.UNSURE, ["art. 19a ust. 5"]),
    (INS, Landlord.UNSURE, ["art. 19f ust. 6"]),
    (UNSURE, Landlord.UNSURE, ["art. 6 ust. 4", "art. 19a ust. 5", "art. 19f ust. 6"]),
    (OKA, Landlord.BUSINESS, ["art. 6 ust. 4", "art. 19a ust. 5", "art. 19f ust. 6"]),
])
def test_citations_and_same_limit_for_every_lease(lease, landlord, articles):
    [finding] = findings(make_return(2, "months", quote=clause("2 miesięcy")), lease=lease, landlord=landlord)
    assert finding.status == CONFLICT
    assert [s.article for s in finding.sources] == articles
    pages = {"art. 6 ust. 4": 4, "art. 19a ust. 5": 12, "art. 19f ust. 6": 13}
    assert all(s.url.endswith(f"#page={pages[s.article]}") for s in finding.sources)


def test_indexation_cites_why_it_applies_to_other_lease_types():
    def articles(lease):
        return [s.article for s in findings(GOOD, CONTRACT, lease, indexation=indexation(
            True, "Kaucja nie podlega waloryzacji"))[1].sources]
    assert articles(OKA) == ["art. 6 ust. 3", "art. 19e"]
    assert articles(INS) == ["art. 6 ust. 3", "art. 19j"]


@pytest.mark.parametrize("text, expected", [
    ("w terminie 14 dni", (14, "days")), ("w 14-dniowym terminie", (14, "days")),
    ("w terminie trzydziestu dni", (30, "days")), ("w terminie trzydziestu (30) dni", (30, "days")),
    ("w terminie dwóch tygodni", (2, "weeks")), ("w ciągu tygodnia", (1, "weeks")),
    ("w terminie jednego miesiąca", (1, "months")), ("w ciągu 1 miesiąca", (1, "months")),
    ("w ciągu trzech miesięcy", (3, "months")), ("termin wynosi 3 miesiące", (3, "months")),
    ("w terminie 10 dni roboczych", (10, "working_days")), ("w ciągu 45 dni kalendarzowych", (45, "days")),
    ("w terminie jednego miesiąca od dnia opróżnienia", (1, "months")),
])
def test_polish_deadlines(text, expected):
    assert deadlines_in(text) == {(D(expected[0]), expected[1])}


@pytest.mark.parametrize("text", ["do 10. dnia następnego miesiąca", "31 stycznia 2028 r.", "czynsz za dwa lokale"])
def test_dates_are_not_read_as_deadlines(text):
    assert deadlines_in(text) == set()
