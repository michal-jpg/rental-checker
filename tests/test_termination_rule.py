"""Rule R4: when may the landlord end the lease? Expected results were written before the rule."""

import pytest

from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.termination import check_termination
from rental_checker.verify import quote_in_contract

STD, OKA, INS, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE
OK, CHECK, CONFLICT = Status.NO_PROBLEM, Status.CHECK, Status.CONFLICT


def check(text, lease=STD, landlord=Landlord.UNSURE):
    return check_termination(text, lease, landlord)


def found(text, lease=STD, landlord=Landlord.UNSURE):
    return {f.rule_id: f.status for f in check(text, lease, landlord)}


@pytest.mark.parametrize("text", [
    "Każda ze stron może wypowiedzieć umowę z zachowaniem miesięcznego okresu wypowiedzenia.",
    "Stronom przysługuje prawo do wcześniejszego rozwiązania umowy z zachowaniem trzymiesięcznego okresu wypowiedzenia.",
    "Umowa może zostać wypowiedziana przez każdą ze stron z zachowaniem trzymiesięcznego wypowiedzenia.",
    "Wynajmujący może wypowiedzieć umowę z miesięcznym wypowiedzeniem.",
    "Umowę może wypowiedzieć każda ze stron z zachowaniem miesięcznego okresu wypowiedzenia.",
    "Wynajmujący może wypowiedzieć umowę w każdym czasie bez podania przyczyny, na trzy miesiące naprzód.",
    "Najem może być rozwiązany przez Wynajmującego z zachowaniem dwumiesięcznego okresu wypowiedzenia.",
])
def test_ending_the_lease_without_a_reason_is_a_conflict_in_every_type(text):
    for lease in (STD, OKA, INS):
        assert found(text, lease) == {"R4": CONFLICT}
    assert found(text, UNSURE) == {"R4": CHECK}


@pytest.mark.parametrize("text, want", [
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, jeżeli Najemca zalega z czynszem za jeden pełny okres płatności.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca zalega z czynszem za dwa pełne okresy płatności.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca zalega z czynszem za 2 miesiące.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca opóźnia się z zapłatą czynszu o 14 dni.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, jeżeli Najemca zalega z czynszem.", CHECK),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca zalega z czynszem za trzy pełne okresy płatności.", CHECK),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca jest w zwłoce z zapłatą czynszu za co najmniej "
     "trzy pełne okresy płatności, pomimo uprzedzenia na piśmie i dodatkowego, miesięcznego terminu do zapłaty.", None),
])
def test_arrears_in_a_standard_lease(text, want):
    assert found(text).get("R4-arrears") == want
    assert found(text, OKA).get("R4-arrears") == (want and CHECK)


@pytest.mark.parametrize("text, want", [
    ("Wynajmujący może rozwiązać umowę ze skutkiem natychmiastowym, jeżeli Najemca niszczy lokal pomimo pisemnego upomnienia.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę bez zachowania okresu wypowiedzenia, gdy Najemca podnajął lokal bez zgody.", CONFLICT),
    ("Wynajmujący ma prawo rozwiązać umowę z 14-dniowym wypowiedzeniem, gdy Najemca podnajął lokal bez zgody.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę z tygodniowym wypowiedzeniem, gdy Najemca podnajął lokal bez zgody.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca podnajął lokal bez zgody.", None),
])
def test_notice_in_a_standard_lease(text, want):
    assert found(text).get("R4-notice") == want
    assert found(text, INS).get("R4-notice") == (want and CHECK)


@pytest.mark.parametrize("text, want", [
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód w przypadku sprzedaży lokalu.", CONFLICT),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód z ważnych przyczyn.", CHECK),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód w razie naruszenia przez Najemcę postanowień umowy.", CHECK),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca narusza regulamin budynku.", CHECK),
])
def test_other_grounds(text, want):
    assert found(text) == {"R4-grounds": want}
    assert found(text, OKA) == {"R4-grounds": CHECK}


@pytest.mark.parametrize("text", [
    "Wynajmujący może wypowiedzieć umowę wyłącznie z przyczyn określonych w art. 11 ustawy o ochronie praw lokatorów.",
    "Wynajmujący może wypowiedzieć najem na miesiąc naprzód, na koniec miesiąca, gdy Najemca podnajął lokal bez zgody.",
    "Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, na koniec miesiąca kalendarzowego, jeżeli Najemca:\n"
    "1) pomimo pisemnego upomnienia używa lokalu w sposób sprzeczny z umową;\n"
    "2) jest w zwłoce z zapłatą czynszu za co najmniej trzy pełne okresy płatności, pomimo uprzedzenia go na piśmie "
    "i wyznaczenia dodatkowego, miesięcznego terminu do zapłaty;\n3) podnajął lokal bez pisemnej zgody.",
])
def test_grounds_from_the_act_are_fine(text):
    for lease in (STD, OKA, INS):
        assert found(text, lease) == {"R4": OK}


@pytest.mark.parametrize("text, want", [  # gaps found on real leases
    ("Każda ze stron może wypowiedzieć umowę najmu zgodnie z postanowieniami podpisanej umowy.", {"R4": OK}),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód w razie opóźnienia z zapłatą czynszu za jeden pełen okres płatności.",
     {"R4-arrears": CONFLICT}),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, jeżeli Najemca mimo pisemnego uprzedzenia i dodatkowego terminu "
     "przez trzy pełne okresy płatności zalega z czynszem.", {"R4": OK}),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, jeżeli pomimo pisemnego uprzedzenia i dodatkowego terminu "
     "Najemca zalega z czynszem za przynajmniej 3 pełne okresy.", {"R4": OK}),
    ("Wynajmujący może rozwiązać umowę bez zachowania okresu wypowiedzenia, jeżeli Najemca utrudnia korzystanie z innych lokali.",
     {"R4-notice": CONFLICT}),
])
def test_wordings_from_real_texts(text, want):
    assert found(text) == want


@pytest.mark.parametrize("text, want", [  # missed in the first unseen rulings
    ("Wynajmujący zastrzega sobie prawo do wypowiedzenia umowy bez zachowania terminów wypowiedzenia, jeżeli Najemca zalega "
     "z opłatami za dwa pełne okresy płatności.", {"R4-arrears": CONFLICT, "R4-notice": CONFLICT}),
    ("Wynajmującemu służy prawo wypowiedzenia umowy z miesięcznym wyprzedzeniem.", {"R4": CONFLICT}),
    ("Każda ze stron mogła wypowiedzieć umowę z zachowaniem trzymiesięcznego okresu wypowiedzenia.", {"R4": CONFLICT}),
    ("Umowa może być wypowiedziana na sześć miesięcy naprzód.", {"R4": CONFLICT}),
    ("Strony dopuszczają możliwość rozwiązania umowy ze skutkiem natychmiastowym w przypadku braku opłat.",
     {"R4-arrears": CHECK, "R4-notice": CONFLICT}),
    ("Umowa ulega rozwiązaniu bez oświadczenia Wynajmującego w razie niewpłacenia czynszu za kolejne dwa miesiące.",
     {"R4-arrears": CONFLICT}),
    # From the second unseen rulings:
    ("Rozwiązanie umowy może nastąpić jedynie za 6-miesięcznym wypowiedzeniem.", {"R4": CONFLICT}),
    ("Wynajmującemu przysługuje prawo wypowiedzenia najmu w warunkach przewidzianych w § 14 umowy.", {"R4": OK}),
    ("Umowa może zostać wypowiedziana przez Najemcę z miesięcznym wypowiedzeniem.", {}),
    ("Najemcy przysługuje prawo wypowiedzenia umowy z miesięcznym wypowiedzeniem.", {}),
    ("Wynajmujący ma prawo podnieść opłaty z zachowaniem miesięcznego okresu wypowiedzenia.", {}),
    ("Strony mogą przewidzieć dodatkowe przypadki wcześniejszego wypowiedzenia.", {}),
    ("Brak oświadczenia Wynajmującego może prowadzić do wypowiedzenia umowy.", {}),
    ("Umowa ulega rozwiązaniu z upływem okresu, na który została zawarta.", {}),
    ("Umowa może zostać rozwiązana w dowolnym terminie za zgodą obu Stron.", {}),
])
def test_more_ways_to_say_it(text, want):
    assert found(text) == want


def test_a_ground_hidden_in_a_list_is_found():
    text = ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, jeżeli Najemca:\n"
            "1) podnajął lokal bez pisemnej zgody;\n2) zalega z czynszem za jeden okres płatności.\n"
            "3. Najemca może wypowiedzieć umowę z miesięcznym wypowiedzeniem.")
    [finding] = check(text)
    assert (finding.rule_id, finding.status) == ("R4-arrears", CONFLICT)
    assert "jeden okres" in finding.quotes[-1] and all(quote_in_contract(q, text) for q in finding.quotes)


@pytest.mark.parametrize("text", [
    "Najemca może wypowiedzieć umowę z miesięcznym okresem wypowiedzenia.",
    "Najemca może rozwiązać umowę ze skutkiem natychmiastowym, jeżeli Wynajmujący nie usunie wad lokalu.",
    "Strony mogą rozwiązać umowę w każdym czasie za porozumieniem stron.",
    "Wynajmujący może podwyższyć czynsz, wypowiadając jego wysokość na trzy miesiące naprzód.",
    "Po rozwiązaniu umowy Wynajmujący zwróci kaucję w ciągu miesiąca.",
    "W razie rozwiązania umowy Najemca może zabrać swoje meble, a Wynajmujący sporządzi protokół.",
    "Wynajmujący nie może wypowiedzieć umowy przed upływem roku.",
    "Umowa zostaje zawarta na czas oznaczony i wygasa z jego upływem.",
])
def test_other_clauses_are_left_alone(text):
    for lease in Lease:
        assert found(text, lease) == {}


def test_lost_replacement_flat_allows_seven_days_in_okazjonalny():
    text = ("Wynajmujący może wypowiedzieć umowę z siedmiodniowym okresem wypowiedzenia, jeżeli Najemca nie przedstawi "
            "nowego oświadczenia o innym lokalu zgodnie z art. 19a ust. 3 ustawy.")
    assert found(text, OKA) == {"R4": OK}


@pytest.mark.parametrize("lease, landlord", [
    (UNSURE, Landlord.UNSURE), (OKA, Landlord.BUSINESS), (INS, Landlord.NOT_BUSINESS)])
def test_uncertain_lease_type_never_gives_a_conflict(lease, landlord):
    text = "Wynajmujący może rozwiązać umowę ze skutkiem natychmiastowym, gdy Najemca zalega za jeden okres płatności lub sprzeda lokal."
    assert set(found(text, lease, landlord).values()) == {CHECK}


@pytest.mark.parametrize("text, lease, rule, article, page", [
    ("Wynajmujący może wypowiedzieć umowę z miesięcznym wypowiedzeniem.", STD, "R4", "art. 11 ust. 1", 8),
    ("Wynajmujący może wypowiedzieć umowę z miesięcznym wypowiedzeniem.", OKA, "R4", "art. 673 § 3", 71),
    ("Wynajmujący może wypowiedzieć umowę na miesiąc naprzód, gdy Najemca zalega z czynszem.", STD, "R4-arrears", "art. 11 ust. 2 pkt 2", 9),
    ("Wynajmujący może wypowiedzieć umowę natychmiast, gdy Najemca podnajął lokal.", STD, "R4-notice", "art. 11 ust. 2", 9),
])
def test_citations(text, lease, rule, article, page):
    finding = next(f for f in check(text, lease) if f.rule_id == rule)
    assert finding.sources[0].article == article and finding.sources[0].url.endswith(f"#page={page}")
    assert finding.question and finding.sources[0].review_status == "not reviewed by a lawyer"
