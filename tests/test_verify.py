from decimal import Decimal as D

import pytest

from conftest import make_facts
from rental_checker.verify import amounts_in, deadlines_in, quote_in_contract, verify

TEXT = """§ 3. Czynsz najmu wynosi 2 500,00 zł
miesięcznie. § 4. Najemca wpłaci kaucję w wysokości 20 000,00 zł. Strony podpisały."""
RENT_Q = "Czynsz najmu wynosi 2 500,00 zł miesięcznie"
DEP_Q = "Najemca wpłaci kaucję w wysokości 20 000,00 zł"


def test_quote_may_differ_only_in_whitespace():
    assert quote_in_contract(RENT_Q, TEXT)                    # line break in the contract
    assert quote_in_contract(RENT_Q.replace(" ", "\u00a0"), TEXT)


@pytest.mark.parametrize("bad", [
    "Czynsz najmu wynosi 2 600,00 zł miesięcznie",            # changed number
    "czynsz najmu wynosi 2 500,00 zł miesięcznie",            # changed letter case
    "Czynsz najmu wynosi ... miesięcznie",                    # shortened
    "Najemca zapłaci karę umowną 5 000 zł",                   # invented
    "zł", "", None,                                           # too short to prove anything
])
def test_other_quotes_are_rejected(bad):
    assert not quote_in_contract(bad, TEXT)


def test_good_facts_pass():
    v = verify(make_facts(20000, 2500, deposit_quote=DEP_Q, rent_quote=RENT_Q), TEXT)
    assert (v.deposit, v.rent) == (D(20000), D(2500))
    assert (v.deposit_quote, v.rent_quote) == (DEP_Q, RENT_Q)


def test_invented_quote_drops_the_fact_and_the_quote():
    v = verify(make_facts(99999, 2500, deposit_quote="Kaucja wynosi 99 999 zł", rent_quote=RENT_Q), TEXT)
    assert v.deposit is None and v.deposit_quote is None
    assert v.rent == D(2500)


def test_real_quote_with_a_wrong_number_drops_the_fact():
    v = verify(make_facts(2000, 2500, deposit_quote=DEP_Q, rent_quote=RENT_Q), TEXT)
    assert v.deposit is None and v.deposit_quote is None


def test_unclear_status_drops_the_fact():
    v = verify(make_facts(20000, 2500, deposit_quote=DEP_Q, rent_quote=RENT_Q,
                          deposit_status="unclear"), TEXT)
    assert v.deposit is None


def test_other_currency_is_not_read_as_zloty():
    text = "Najemca wpłaci kaucję w wysokości 2 000 EUR przy podpisaniu."
    v = verify(make_facts(2000, deposit_quote="kaucję w wysokości 2 000 EUR", rent_status="not_found"), text)
    assert v.deposit is None


@pytest.mark.parametrize("words, months", [
    ("kaucję w wysokości dwukrotności miesięcznego czynszu", 2),
    ("kaucję w wysokości sześciokrotności miesięcznego czynszu", 6),
    ("kaucję w wysokości 7-krotności miesięcznego czynszu", 7),
    ("kaucję równą trzem miesięcznym czynszom", 3),
])
def test_multiples_must_also_appear_in_the_quote(words, months):
    v = verify(make_facts(months=months or 3, deposit_quote=words, rent_status="not_found"), f"Najemca wpłaci {words}.")
    assert v.deposit_months == (None if months is None else D(months))


@pytest.mark.parametrize("text, amount", [
    ("2500 zł", "2500"), ("2 500 zł", "2500"), ("2.500,00 zł", "2500"), ("2500,50 zł", "2500.50"),
    ("2500.50 zł", "2500.50"), ("12 000,- zł", "12000"), ("1 250 000 zł", "1250000"),
])
def test_polish_number_formats(text, amount):
    assert D(amount) in amounts_in(text)


def test_digits_inside_a_larger_number_do_not_count():
    assert D(500) not in amounts_in("2 500,00 zł")


@pytest.mark.parametrize("contract, quote", [
    ("Czynsz: 12 500 zł miesięcznie", "500 zł miesięcznie"),     # starts inside 12 500
    ("Kaucja wynosi 20 000 000 zł", "Kaucja wynosi 20 000"),     # stops inside 20 000 000
])
def test_quote_may_not_cut_a_number_in_half(contract, quote):
    assert not quote_in_contract(quote, contract)


def test_quote_may_be_followed_by_a_new_numbered_point():
    assert quote_in_contract("Kaucja wynosi 20 000", "Kaucja wynosi 20 000\n4. Czynsz")


def test_multiple_the_ai_worked_out_itself_is_ignored_when_the_amount_is_proven():
    """Bielik does this. The code calculates the multiple anyway, so nothing is lost."""
    v = verify(make_facts(20000, 2500, months=8, deposit_quote=DEP_Q, rent_quote=RENT_Q), TEXT)
    assert (v.deposit, v.deposit_months) == (D(20000), None)


def test_multiple_that_contradicts_the_quote_still_drops_the_fact():
    quote = "kaucję w wysokości dwukrotności czynszu, tj. 5 000 zł"
    v = verify(make_facts(5000, months=3, deposit_quote=quote, rent_status="not_found"), f"Najemca wpłaci {quote}.")
    assert v.deposit is None and v.deposit_months is None


def test_calculated_multiple_alone_is_not_accepted():
    quote = "Najemca wpłaci kaucję przy podpisaniu"
    v = verify(make_facts(months=2, deposit_quote=quote, rent_status="not_found"), f"{quote}.")
    assert v.deposit_months is None


@pytest.mark.parametrize("text, deadline", [
    ("sześć tygodni po opuszczeniu lokalu", (6, "weeks")),
    ("dwa miesiące od wydania lokalu", (2, "months")),
    ("dwadzieścia jeden dni od wydania lokalu", (21, "days")),
    ("zwrot kaucji: miesiąc, licząc od opróżnienia lokalu", (1, "months")),
    ("miesiąc od opróżnienia lokalu", (1, "months")),
    ("termin to 1 tydzień od wydania lokalu", (1, "weeks")),
])
def test_deadlines_in_basic_word_forms(text, deadline):
    assert deadlines_in(text) == {(D(deadline[0]), deadline[1])}


@pytest.mark.parametrize("text", ["czynsz za miesiąc z góry", "ostatni miesiąc najmu"])
def test_a_month_that_is_not_a_deadline(text):
    assert deadlines_in(text) == set()


@pytest.mark.parametrize("quote, months", [
    ("Kaucja jest równa dwóm miesięcznym czynszom", 2),
    ("Kaucja stanowi równowartość trzech czynszów", 3),
    ("Kaucja w wysokości 2 miesięcznych czynszów", 2),
])
def test_multiple_written_without_the_word_krotnosc(quote, months):
    v = verify(make_facts(months=months, deposit_quote=quote, rent_status="not_found"), f"{quote}.")
    assert v.deposit_months == D(months)


@pytest.mark.parametrize("text, named", [
    ("Wynajmujący nie pobiera kaucji.", False),
    ("Kaucja nie jest pobierana.", False),
    ("Najem odbywa się bez kaucji.", False),
    ("Kaucja wynosi 2 000 zł. Za klucze nie pobiera się kaucji.", True),
])
def test_a_contract_that_says_there_is_no_deposit(text, named):
    assert verify(make_facts(deposit_status="not_found", rent_status="not_found"), text).names_deposit is named
