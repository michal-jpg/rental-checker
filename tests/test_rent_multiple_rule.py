"""Rule R6: charges set as a multiple of the rent. Expected results were written before the rule."""

import pytest

from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.rent_multiple import check_rent_multiple
from rental_checker.verify import quote_in_contract

STD, OKA, INS, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE


def check(text, lease=STD, landlord=Landlord.UNSURE):
    return check_rent_multiple(text, lease, landlord)


OVERSTAY = [
    ("Za zajmowanie lokalu bez tytułu prawnego Najemca zapłaci 300% czynszu miesięcznie.", "3-krotność"),
    ("Za bezumowne korzystanie z lokalu Najemca płaci odszkodowanie w wysokości 200 % ostatniego czynszu.", "2-krotność"),
    ("Jeżeli Najemca nie opuści lokalu w terminie, zapłaci dwukrotność czynszu za każdy miesiąc.", "2-krotność"),
    ("W razie nieopróżnienia mieszkania Najemcę obciąża opłata w wysokości trzykrotnej stawki najmu.", "3-krotność"),
    ("Za zwłokę w wydaniu lokalu należy się kara umowna równa podwójnej stawce czynszu.", "2-krotność"),
    ("W przypadku opóźnienia w zwrocie lokalu Najemca płaci 5-krotność miesięcznego czynszu.", "5-krotność"),
    ("Za bezumowne korzystanie z lokalu należy się czynsz powiększony o 50%.", "1,5-krotność"),
    ("Za korzystanie z lokalu bez tytułu prawnego Najemca uiszcza czynsz w potrójnej wysokości.", "3-krotność"),
    ("Za każdy miesiąc pozostawania w lokalu po zakończeniu najmu Najemca zapłaci 150 procent czynszu.", "1,5-krotność"),
    # Two gaps found on real contracts and practice clauses after the first version.
    ("Za każdy dzień zwłoki w wydaniu pokoju Najemca zapłaci karę w wysokości 200% stawki dziennej.", "2-krotność"),
    ("Za każdy miesiąc zajmowania lokalu po wygaśnięciu umowy należy się dwukrotność czynszu.", "2-krotność"),
    # Gaps found in court rulings the rule had never seen.
    ("Za opóźnienie w przekazaniu lokalu Najemca zapłaci odszkodowanie do wysokości 3-krotnego czynszu.", "3-krotność"),
    # A small daily percentage adds up: 10% a day is about three rents a month.
    ("Za zwłokę w opróżnieniu lokalu Najemca zapłaci 10% miesięcznego czynszu za każdy dzień.", "3-krotność"),
]


@pytest.mark.parametrize("text, multiple", OVERSTAY)
def test_more_than_the_rent_for_staying_is_worth_checking(text, multiple):
    [finding] = check(text)
    assert finding.status is Status.CHECK and finding.rule_id == "R6"
    assert multiple in finding.explanation and finding.question
    assert finding.sources[0].article == "art. 18 ust. 1 i 2"


@pytest.mark.parametrize("text", [
    "Za palenie w lokalu Najemca zapłaci karę umowną w wysokości 200% czynszu.",
    "Podnajem bez zgody skutkuje karą umowną równą sześciokrotności czynszu miesięcznego.",
    "Najemca będzie zobowiązany do zapłaty 200% obowiązującej stawki czynszu.",
])
def test_other_charges_cite_the_rules_on_penalties(text):
    [finding] = check(text)
    assert (finding.rule_id, finding.status) == ("R6-penalty", Status.CHECK)
    assert "kodeks cywilny" in finding.sources[0].act.lower()
    assert finding.sources[0].article == "art. 483 § 1 i art. 484 § 2"


@pytest.mark.parametrize("text", [
    "Kaucja wynosi dwukrotność miesięcznego czynszu.",
    "Najemca zapłaci kaucję w wysokości 200% czynszu.",
    "W razie opróżnienia lokalu kaucja podlega zwrotowi w kwocie odpowiadającej 12-krotności czynszu.",
    "Za zajmowanie lokalu bez tytułu prawnego Najemca zapłaci odszkodowanie w wysokości 100% czynszu.",
    "Za bezumowne korzystanie z lokalu Najemca płaci kwotę odpowiadającą dotychczasowemu czynszowi.",
    "Najemca zapłaci odsetki w wysokości dwukrotności odsetek ustawowych od zaległego czynszu.",
    "Wynajmujący może podwyższyć czynsz o 5% raz w roku.",
    "Czynsz powiększony o 23% podatku VAT płatny jest do 10. dnia miesiąca.",
    "Wynajmujący może wypowiedzieć umowę, gdy zaległości przekroczą trzykrotność czynszu.",
    "Wynajmujący może wypowiedzieć umowę, gdy Najemca ma do zapłaty zadłużenie przekraczające znacznie trzykrotność czynszu.",
    "Jeżeli Najemca dwukrotnie zapłaci czynsz, Wynajmujący zwróci nadpłatę.",
    "Najemca poddaje się egzekucji co do zapłaty odszkodowania za bezumowne korzystanie do kwoty 12-krotności czynszu.",
    "Najemca zapłaci odszkodowanie w wysokości miesięcznego czynszu (czterokrotność okresowego czynszu), gdy nie opuści lokalu.",
    "Za każdy dzień zwłoki w wydaniu pokoju Najemca zapłaci 50% stawki dziennej.",
    "Za zwłokę w wydaniu lokalu Najemca zapłaci 1% miesięcznego czynszu za każdy dzień.",
    "W razie braku wodomierza opłata za wodę wynosi trzykrotność średniego zużycia. Czynsz wynosi 2 000 zł.",
])
def test_fair_lookalikes_are_not_flagged(text):
    assert check(text) == []


@pytest.mark.parametrize("lease, landlord, articles", [
    (STD, Landlord.UNSURE, ["art. 18 ust. 1 i 2"]),
    (OKA, Landlord.NOT_BUSINESS, ["art. 18 ust. 1 i 2", "art. 19e"]),
    (INS, Landlord.BUSINESS, ["art. 18 ust. 1 i 2", "art. 19j"]),
    (UNSURE, Landlord.UNSURE, ["art. 18 ust. 1 i 2", "art. 19e", "art. 19j"]),
    (OKA, Landlord.BUSINESS, ["art. 18 ust. 1 i 2", "art. 19e", "art. 19j"]),
])
def test_citations_match_the_lease_type(lease, landlord, articles):
    [finding] = check(OVERSTAY[0][0], lease, landlord)
    assert [s.article for s in finding.sources] == articles
    assert all(s.checked_on and s.review_status == "not reviewed by a lawyer" for s in finding.sources)


def test_quote_is_the_exact_sentence_even_when_the_pdf_breaks_lines():
    text = ("§ 9. Najemca zwróci klucze. Za zajmowanie lokalu bez tytułu\nprawnego Najemca zapłaci 300 %\nczynszu. "
            "Umowę sporządzono w dwóch egzemplarzach.")
    [finding] = check(text)
    assert finding.quotes == ("Za zajmowanie lokalu bez tytułu prawnego Najemca zapłaci 300 % czynszu.",)
    assert quote_in_contract(finding.quotes[0], text)


def test_a_very_long_sentence_still_gives_a_usable_quote():
    text = "Strony ustalają, że " + "najemca dba o lokal, " * 60 + OVERSTAY[0][0] + " " + "oraz dba o czystość, " * 60
    [finding] = check(text)
    assert "300% czynszu" in finding.quotes[0] and quote_in_contract(finding.quotes[0], text)


def test_two_clauses_of_one_kind_are_one_finding_with_both_quotes():
    [finding] = check(OVERSTAY[0][0] + " " + OVERSTAY[1][0])
    assert len(finding.quotes) == 2 and "3-krotność" in finding.explanation


def test_never_says_illegal():
    for text, _ in OVERSTAY:
        [finding] = check(text)
        assert finding.status is not Status.CONFLICT and "nielegaln" not in finding.explanation
