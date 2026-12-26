"""Rule R5: missing essentials. Expected results were written before the rule."""

import pytest

from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.essentials import check_essentials

STANDARD, OKAZ, INST, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE
CONFLICT, MISSING, CHECK, PRACTICE, NO_PROBLEM = (
    Status.CONFLICT, Status.MISSING, Status.CHECK, Status.PRACTICE, Status.NO_PROBLEM)

PARTIES = "Umowa zawarta pomiędzy Janem, zwanym dalej Wynajmującym, a Anną, zwaną dalej Najemcą."
FLAT = "Wynajmujący oddaje Najemcy do używania lokal mieszkalny położony w Krakowie przy [ADRES]."
RENT = "Czynsz najmu wynosi 2 500,00 zł miesięcznie."
TERM = "Umowa zostaje zawarta na czas oznaczony od 1 lutego 2027 r. do 31 stycznia 2028 r."
PROTOCOL = "Wydanie lokalu nastąpi na podstawie protokołu zdawczo-odbiorczego."
NOTARIAL = "Najemca złoży w formie aktu notarialnego oświadczenie o poddaniu się egzekucji."
OTHER_FLAT = "Najemca wskazuje inny lokal, w którym będzie mógł zamieszkać w razie egzekucji."
CONSENT = "Załącznikiem jest oświadczenie właściciela tego lokalu o wyrażeniu zgody na zamieszkanie Najemcy."
PAYMENT = "Czynsz jest płatny z góry do 10. dnia każdego miesiąca na rachunek bankowy Wynajmującego."
METERS = "W dniu wydania strony spiszą stan liczników."
EQUIPMENT = "Lista wyposażenia stanowi załącznik nr 2."
BILLS = "Najemca pokrywa opłaty za energię elektryczną, gaz i wodę."
GOOD = [PAYMENT, METERS, EQUIPMENT, BILLS]
CORE = [PARTIES, FLAT, RENT]
FULL = {STANDARD: [*CORE, TERM, PROTOCOL, *GOOD],
        OKAZ: [*CORE, TERM, NOTARIAL, OTHER_FLAT, CONSENT, *GOOD],
        INST: [*CORE, TERM, NOTARIAL, *GOOD],
        UNSURE: [*CORE, *GOOD]}


def check(parts, lease=STANDARD, landlord=Landlord.UNSURE):
    text = "\n".join(parts) if isinstance(parts, list) else parts
    return {f.rule_id: f for f in check_essentials(text, lease, landlord)}


def without(lease, *parts, add=()):
    return [p for p in FULL[lease] if p not in parts] + list(add)


@pytest.mark.parametrize("lease", FULL)
def test_nothing_is_reported_when_everything_is_there(lease):
    found = check(FULL[lease], lease)
    assert {k: f.status for k, f in found.items()} == {"R5": NO_PROBLEM}


# --- parties, flat, rent -------------------------------------------------------------------------

@pytest.mark.parametrize("part, word", [(PARTIES, "strony"), (FLAT, "lokal"), (RENT, "czynsz")])
def test_missing_core_element_is_named(part, word):
    text = {PARTIES: "Lokal mieszkalny położony w Krakowie przy [ADRES]. Czynsz wynosi 2 500 zł.",
            FLAT: "\n".join([PARTIES, RENT]), RENT: "\n".join([PARTIES, FLAT])}[part]
    finding = check(text)["R5"]
    assert finding.status is MISSING and word in finding.explanation
    assert finding.sources[0].article == "art. 659 § 1" and finding.sources[0].url.endswith("#page=69")


@pytest.mark.parametrize("rent", [
    "Czynsz najmu wynosi 2 500,00 zł miesięcznie.",
    "Najemca zobowiązuje się płacić czynsz w wysokości 1800 PLN.",
    "Strony ustalają miesięczny czynsz na kwotę 2.800,- złotych.",
    "Tytułem czynszu Najemca będzie płacić co miesiąc kwotę 3000 zł.",
    "Opłata miesięczna za najem pokoju wynosi 900 zł.",
])
def test_rent_amount_is_recognised(rent):
    assert check([PARTIES, FLAT, TERM, PROTOCOL, rent])["R5"].status is NO_PROBLEM


@pytest.mark.parametrize("rent", [
    "Czynsz najmu wynosi ................ zł miesięcznie.",
    "Czynsz najmu wynosi ________ zł miesięcznie.",
    "Czynsz najmu wynosi ………… (słownie: …………).",
    "Najemca płaci czynsz zgodnie z cennikiem.",
])
def test_rent_without_an_amount_is_worth_checking(rent):
    """A blank or a reference elsewhere: the rent exists, but this file doesn't say how much it is."""
    finding = check([PARTIES, FLAT, TERM, PROTOCOL, rent])["R5-rent"]
    assert finding.status is CHECK and "czynsz" in finding.quotes[0].lower()


def test_the_deposit_is_not_taken_for_the_rent():
    text = [PARTIES, FLAT, TERM, PROTOCOL, "Najemca wpłaci kaucję w wysokości 5 000 zł."]
    assert check(text)["R5"].status is MISSING


def test_core_elements_are_checked_for_every_type_even_if_unsure():
    for lease in FULL:
        assert check("Regulamin porządku domowego.", lease)["R5"].status is MISSING


# --- how long ------------------------------------------------------------------------------------

@pytest.mark.parametrize("lease, article, page", [(OKAZ, "art. 19a ust. 1", 11), (INST, "art. 19f ust. 2", 13)])
def test_indefinite_term_conflicts_with_the_fixed_term_types(lease, article, page):
    clause = "Umowa zostaje zawarta na czas nieoznaczony."
    finding = check(without(lease, TERM, add=[clause]), lease)["R5-term"]
    assert finding.status is CONFLICT and finding.quotes == (clause,)
    assert finding.sources[0].article == article and finding.sources[0].url.endswith(f"#page={page}")


@pytest.mark.parametrize("lease", [STANDARD, UNSURE])
def test_indefinite_term_is_fine_otherwise(lease):
    assert "R5-term" not in check(without(lease, TERM, add=["Umowa zostaje zawarta na czas nieokreślony."]), lease)


def test_no_term_at_all():
    assert check(without(OKAZ, TERM), OKAZ)["R5-term"].status is MISSING
    assert "R5-term" not in check(without(STANDARD, TERM))


def test_a_form_offering_both_terms_is_only_worth_checking():
    both = "Umowa zostaje zawarta na czas oznaczony do dnia ..... / na czas nieoznaczony (niepotrzebne skreślić)."
    assert check(without(OKAZ, TERM, add=[both]), OKAZ)["R5-term"].status is CHECK


@pytest.mark.parametrize("term", [
    "Umowa zostaje zawarta na czas oznaczony 12 lat.",
    "Umowa zostaje zawarta na okres dwunastu lat.",
    "Umowę zawarto na czas oznaczony od 1 lutego 2027 r. do 31 stycznia 2039 r.",
    "Umowę zawarto na czas określony od dnia 01.02.2027 do dnia 31.01.2039.",
])
def test_more_than_ten_years_is_too_long_for_okazjonalny_only(term):
    finding = check(without(OKAZ, TERM, add=[term]), OKAZ)["R5-term"]
    assert finding.status is CONFLICT and "10 lat" in finding.explanation
    assert "R5-term" not in check(without(INST, TERM, add=[term]), INST)


@pytest.mark.parametrize("term", [
    "Umowa zostaje zawarta na czas oznaczony 10 lat.",
    "Umowa zostaje zawarta na czas określony od 1 lutego 2027 r. do 31 stycznia 2037 r.",
    "Umowa zostaje zawarta na okres 12 miesięcy.",
    "Umowa zostaje zawarta na czas oznaczony od dnia ........ do dnia ........ (nie dłużej niż 10 lat).",
    "Umowa obowiązuje od 1 lutego 2027 r. do 31 stycznia 2028 r.",
])
def test_fixed_terms_that_are_fine(term):
    assert "R5-term" not in check(without(OKAZ, TERM, add=[term]), OKAZ)


def test_an_extension_or_a_quote_of_the_law_is_not_the_term():
    more = ["Po upływie tego okresu umowa może zostać przedłużona na czas nieoznaczony.",
            "Najem zawarty na czas dłuższy niż 10 lat poczytuje się za zawarty na czas nieoznaczony."]
    assert "R5-term" not in check(FULL[OKAZ] + more, OKAZ)


# --- attachments ---------------------------------------------------------------------------------

@pytest.mark.parametrize("part, words", [
    (NOTARIAL, "aktu notarialnego"), (OTHER_FLAT, "innego lokalu"), (CONSENT, "zgod")])
def test_each_okazjonalny_attachment(part, words):
    finding = check(without(OKAZ, part), OKAZ)["R5-attachments"]
    assert finding.status is MISSING and words in finding.explanation
    assert "w tym pliku" in finding.explanation  # it may be a separate file
    assert finding.sources[0].article == "art. 19a ust. 2" and finding.sources[0].url.endswith("#page=11")
    others = {NOTARIAL: "aktu notarialnego", OTHER_FLAT: "innego lokalu", CONSENT: "zgod"}
    assert not any(w in finding.explanation for p, w in others.items() if p != part)


def test_instytucjonalny_needs_only_the_notarial_statement():
    finding = check(without(INST, NOTARIAL), INST)["R5-attachments"]
    assert finding.status is MISSING and finding.sources[0].article == "art. 19f ust. 3"
    assert "innego lokalu" not in finding.explanation


@pytest.mark.parametrize("lease", [STANDARD, UNSURE])
def test_other_types_need_no_attachments(lease):
    assert "R5-attachments" not in check(FULL[lease], lease)


def test_the_landlords_notarised_demand_is_not_the_tenants_statement():
    demand = "Wynajmujący doręczy żądanie opróżnienia lokalu z podpisem notarialnie poświadczonym."
    assert "aktu notarialnego" in check(without(OKAZ, NOTARIAL, add=[demand]), OKAZ)["R5-attachments"].explanation


def test_losing_the_other_flat_is_not_naming_it():
    lost = "W razie utraty możliwości zamieszkania Najemca wskaże w terminie 21 dni inny lokal, w którym może zamieszkać."
    assert "innego lokalu" in check(without(OKAZ, OTHER_FLAT, add=[lost]), OKAZ)["R5-attachments"].explanation


def test_nuisance_to_other_flats_is_not_the_other_flat():
    other = "Najemca nie może czynić uciążliwym korzystania z innych lokali w budynku."
    assert "innego lokalu" in check(without(OKAZ, OTHER_FLAT, add=[other]), OKAZ)["R5-attachments"].explanation


# --- the landlord --------------------------------------------------------------------------------

RUNS = "Wynajmujący oświadcza, że prowadzi działalność gospodarczą w zakresie wynajmowania lokali."
RUNS_NOT = "Wynajmujący oświadcza, że nie prowadzi działalności gospodarczej w zakresie wynajmowania lokali."


@pytest.mark.parametrize("lease, says, article", [
    (OKAZ, RUNS, "art. 19a ust. 1"), (INST, RUNS_NOT, "art. 19f ust. 1")])
def test_contract_says_the_landlord_does_not_fit_the_type(lease, says, article):
    finding = check(FULL[lease] + [says], lease)["R5-landlord"]
    assert finding.status is CONFLICT and finding.quotes == (says,) and finding.sources[0].article == article


@pytest.mark.parametrize("lease, says", [(OKAZ, RUNS_NOT), (INST, RUNS), (STANDARD, RUNS), (STANDARD, RUNS_NOT),
                                         (OKAZ, "Janem, nieprowadzącym działalności gospodarczej w zakresie wynajmu lokali"),
                                         (OKAZ, "Najemca nie będzie prowadził w lokalu działalności gospodarczej."),
                                         (OKAZ, "Najemca prowadzi działalność gospodarczą w zakresie wynajmu aut.")])
def test_landlord_statements_that_fit(lease, says):
    assert "R5-landlord" not in check(FULL[lease] + [says], lease)


@pytest.mark.parametrize("lease, landlord", [(OKAZ, Landlord.BUSINESS), (INST, Landlord.NOT_BUSINESS)])
def test_the_users_own_answers_do_not_fit_together(lease, landlord):
    finding = check(FULL[lease], lease, landlord)["R5-landlord"]
    assert finding.status is CHECK and not finding.quotes


def test_term_is_never_a_conflict_when_the_answers_do_not_fit():
    text = without(OKAZ, TERM, add=["Umowa zostaje zawarta na czas nieoznaczony."])
    assert check(text, OKAZ, Landlord.BUSINESS)["R5-term"].status is CHECK


# --- handover protocol and good practice ---------------------------------------------------------

def test_protocol_in_a_standard_lease_is_never_a_conflict():
    finding = check(without(STANDARD, PROTOCOL))["R5-protocol"]
    assert finding.status is MISSING and "inaczej" in finding.explanation  # art. 6f lets the parties agree otherwise
    assert [s.article for s in finding.sources] == ["art. 6c", "art. 6f"]


@pytest.mark.parametrize("lease", [OKAZ, INST, UNSURE])
def test_protocol_is_checked_only_in_a_standard_lease(lease):
    assert "R5-protocol" not in check(FULL[lease], lease)


@pytest.mark.parametrize("part, words", [
    (PAYMENT, "termin płatności"), (PAYMENT, "sposób płatności"), (METERS, "stan liczników"),
    (EQUIPMENT, "wyposażenia"), (BILLS, "rachunki")])
def test_good_practice_is_kept_apart_and_claims_no_law(part, words):
    finding = check(without(STANDARD, part))["R5-practice"]
    assert finding.status is PRACTICE and words in finding.explanation
    assert finding.sources == () and "nie wymaga" in finding.explanation


def test_billing_by_meter_is_not_an_opening_reading():
    text = without(STANDARD, METERS, add=["Opłaty są rozliczane według wskazań liczników."])
    assert "stan liczników" in check(text)["R5-practice"].explanation


def test_every_problem_has_a_question():
    for lease in FULL:
        assert all(f.question for f in check("Regulamin.", lease).values())


# --- mistakes found on real leases ---------------------------------------------------------------

@pytest.mark.parametrize("rent, given", [
    ("Czynsz strony ustalają na kwotę ______ zł miesięcznie, a kara za spóźnienie to 300 zł.", False),
    ("Tytułem czynszu 3000 zł.", True),
    ("Kwota 3000 zł miesięcznie stanowi czynsz.", True),
    ("Czynsz wynosi 2500 (słownie: dwa tysiące pięćset) złotych.", True),
    ("Czynsz.\nNajemca będzie płacić Wynajmującemu 2 300 zł miesięcznie.", True),
    ("Czynsz administracyjny wynosi ____ zł.\nZa podnajem lokalu grozi kara umowna 3.000,00 zł.", False),
])
def test_only_the_rent_itself_counts_as_its_amount(rent, given):
    assert ("R5-rent" in check([PARTIES, FLAT, PROTOCOL, rent])) is not given


def test_the_quote_shows_the_blank_not_a_heading():
    text = [PARTIES, FLAT, PROTOCOL, "Czynsz i opłaty.", "Czynsz najmu wynosi ........ zł miesięcznie."]
    assert check(text)["R5-rent"].quotes == ("Czynsz najmu wynosi ........ zł miesięcznie.",)


@pytest.mark.parametrize("part, says", [
    (OTHER_FLAT, "Wskazanie lokalu, do którego Najemca będzie mógł się przeprowadzić."),
    (OTHER_FLAT, "Po wygaśnięciu umowy wyprowadzi się do lokalu wskazanego w załączniku nr 2."),
    (CONSENT, "Oświadczenie właściciela lokalu, do którego najemca będzie mógł się przenieść."),
    (NOTARIAL, "Najemca podda się egzekucji w myśl art. 777 § 1 pkt 4 Kodeksu postępowania cywilnego."),
    (NOTARIAL, "Najemca dostarczy notarialnie poświadczone oświadczenie o poddaniu się egzekucji."),
])
def test_other_ways_to_name_the_attachments(part, says):
    assert "R5-attachments" not in check(without(OKAZ, part, add=[says]), OKAZ)


# --- mistakes found on the set-aside leases ------------------------------------------------------

@pytest.mark.parametrize("term", ["Umowa zostaje zawarta na okres [◆].", "Pokój wynajmuje się w dniach od 1.10 do 30.06."])
def test_other_fixed_terms(term):
    assert "R5-term" not in check(without(OKAZ, TERM, add=[term]), OKAZ)


def test_a_form_can_offer_the_other_term_after_a_slash():
    both = "Umowa zostaje zawarta na czas określony od dnia ..... do dnia ..... / nieokreślony."
    assert check(without(OKAZ, TERM, add=[both]), OKAZ)["R5-term"].status is CHECK


def test_a_protocol_only_at_the_end_is_not_a_handover_protocol():
    end = "Z odbioru lokalu po zakończeniu najmu Wynajmujący sporządzi protokół."
    assert check(without(STANDARD, PROTOCOL, add=[end]))["R5-protocol"].status is MISSING


def test_technical_fittings_are_not_a_list_of_equipment():
    text = without(STANDARD, EQUIPMENT, add=["Najemca zwraca równowartość wyposażenia technicznego opisaną w protokole."])
    assert "lista wyposażenia" in check(text)["R5-practice"].explanation


def test_payment_deadline_counted_from_the_invoice():
    text = without(STANDARD, PAYMENT, add=["Opłata za najem pokoju płatna jest na konto w terminie 14 dni od faktury."])
    assert "R5-practice" not in check(text)


def test_rent_without_a_currency():
    assert "R5-rent" not in check([PARTIES, FLAT, PROTOCOL, "Najemca zapłaci czynsz w kwocie 2500 miesięcznie."])


def test_the_quote_is_a_clause_even_if_no_clause_mentions_a_sum():
    text = [PARTIES, FLAT, PROTOCOL, "Czynsz i opłaty.", "Najemca będzie płacić Wynajmującemu czynsz najmu."]
    assert check(text)["R5-rent"].quotes == ("Najemca będzie płacić Wynajmującemu czynsz najmu.",)
