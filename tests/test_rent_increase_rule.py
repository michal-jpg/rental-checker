"""Rule R3: rent increases. Expected results were written before the rule."""

import pytest

from rental_checker.model import Landlord, Lease, Status
from rental_checker.rules.rent_increase import check_rent_increase
from rental_checker.verify import quote_in_contract

STD, OKA, INS, UNSURE = Lease.STANDARD, Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY, Lease.UNSURE
OK, CHECK, CONFLICT = Status.NO_PROBLEM, Status.CHECK, Status.CONFLICT


def check(text, lease=STD, landlord=Landlord.UNSURE):
    return check_rent_increase(text, lease, landlord)


def found(text, lease=STD, landlord=Landlord.UNSURE):
    return {f.rule_id: f.status for f in check(text, lease, landlord)}


@pytest.mark.parametrize("text, status", [
    ("Wynajmujący może podwyższyć czynsz z zachowaniem miesięcznego okresu wypowiedzenia.", CONFLICT),
    ("Wynajmujący może podwyższyć czynsz z dwumiesięcznym wypowiedzeniem.", CONFLICT),
    ("O zmianie wysokości czynszu Najemca zostanie powiadomiony na piśmie z dwutygodniowym wyprzedzeniem.", CONFLICT),
    ("Wynajmujący może wypowiedzieć wysokość czynszu z zachowaniem terminu 30 dni.", CONFLICT),
    ("Podwyżka czynszu następuje z zachowaniem 88 dni wypowiedzenia.", CONFLICT),
    ("Podwyżka czynszu następuje z zachowaniem 90 dni wypowiedzenia.", OK),  # three months have 89 to 92 days
    ("Podwyżka czynszu następuje z zachowaniem 12 tygodni wypowiedzenia.", CONFLICT),
    ("Wynajmujący może podwyższyć czynsz bez wypowiedzenia.", CONFLICT),
    ("Wynajmujący może podwyższyć czynsz ze skutkiem natychmiastowym.", CONFLICT),
    ("Wynajmujący może podwyższyć czynsz z zachowaniem 3-miesięcznego okresu wypowiedzenia.", OK),
    ("Wynajmujący może podwyższyć czynsz, wypowiadając jego wysokość na trzy miesiące naprzód.", OK),
    ("Termin wypowiedzenia wysokości czynszu wynosi 6 miesięcy.", OK),
    ("Wynajmujący może podwyższyć czynsz w każdym czasie.", CHECK),  # no notice period given
    ("Wynajmujący może podwyższyć czynsz zgodnie z art. 8a ustawy o ochronie praw lokatorów.", OK),
])
def test_notice_in_a_standard_lease(text, status):
    assert found(text) == {"R3": status}


@pytest.mark.parametrize("text, status", [
    ("Czynsz może być podwyższany nie częściej niż co 3 miesiące.", CONFLICT),
    ("Wynajmujący może zmienić wysokość czynszu maksymalnie raz na dwa miesiące.", CONFLICT),
    ("Czynsz może być podwyższany raz na kwartał.", CONFLICT),
    ("Podwyższanie czynszu nie może następować częściej niż co sześć miesięcy.", None),
    ("Podwyższenie czynszu może nastąpić nie częściej niż raz w roku.", None),
])
def test_how_often_in_a_standard_lease(text, status):
    assert found(text).get("R3-frequency") == status


@pytest.mark.parametrize("text, status", [
    ("Wynajmujący może podwyższyć czynsz z trzymiesięcznym wypowiedzeniem, informując Najemcę ustnie.", CONFLICT),
    ("O podwyżce czynszu Wynajmujący powiadomi Najemcę SMS-em z trzymiesięcznym wyprzedzeniem.", CONFLICT),
    ("O podwyżce czynszu Wynajmujący powiadomi Najemcę pocztą elektroniczną na trzy miesiące naprzód.", CONFLICT),
    ("O podwyżce czynszu Wynajmujący powiadomi Najemcę pisemnie i e-mailem na trzy miesiące naprzód.", None),
])
def test_form_in_a_standard_lease(text, status):
    assert found(text).get("R3-form") == status


@pytest.mark.parametrize("text", [
    "Czynsz będzie waloryzowany co roku o wskaźnik inflacji ogłaszany przez GUS.",
    "Czynsz najmu podlega corocznej indeksacji według wskaźnika wzrostu cen towarów i usług konsumpcyjnych.",
])
def test_automatic_indexation_is_only_worth_checking(text):
    assert found(text) == {"R3-indexation": CHECK}


@pytest.mark.parametrize("lease", [OKA, INS])
@pytest.mark.parametrize("text, status", [
    ("Wynajmujący może podwyższyć czynsz w każdym czasie.", CHECK),
    ("Wynajmujący może dowolnie podwyższać czynsz z miesięcznym wypowiedzeniem.", CHECK),
    ("Wynajmujący może podwyższyć czynsz raz w roku o wskaźnik inflacji GUS.", OK),
    ("Wynajmujący może podwyższyć czynsz z miesięcznym okresem wypowiedzenia.", OK),
])
def test_other_lease_types_follow_the_contract(lease, text, status):
    assert found(text, lease) == {"R3": status}


@pytest.mark.parametrize("text", [
    "Strony nie przewidują możliwości podwyższania czynszu w trakcie trwania umowy.",
    "Czynsz nie ulegnie podwyższeniu przez cały okres najmu.",
    "Kaucja zostanie zwaloryzowana proporcjonalnie do zmiany czynszu i zwrócona w ciągu miesiąca.",
    "Wynajmujący może wypowiedzieć umowę z miesięcznym wypowiedzeniem, jeżeli Najemca zalega z czynszem.",
    "W razie podwyższenia czynszu Najemca może wypowiedzieć umowę z miesięcznym terminem wypowiedzenia.",
    "Czynsz administracyjny może ulec zmianie z miesięcznym wyprzedzeniem.",
    "Czynsz wynosi 2 000 zł i jest płatny co miesiąc.",
    "Zmiana wysokości czynszu nie wymaga aneksu do umowy.",
    "Strony mogą obniżyć czynsz z miesięcznym wyprzedzeniem.",
])
def test_other_clauses_are_left_alone(text):
    for lease in Lease:
        assert found(text, lease) == {}


@pytest.mark.parametrize("lease, landlord", [
    (UNSURE, Landlord.UNSURE), (OKA, Landlord.BUSINESS), (INS, Landlord.NOT_BUSINESS)])
def test_uncertain_lease_type_never_gives_a_conflict(lease, landlord):
    [finding] = check("Wynajmujący może podwyższyć czynsz z dwumiesięcznym wypowiedzeniem.", lease, landlord)
    assert finding.status is CHECK
    assert [s.article for s in finding.sources] == ["art. 8a ust. 1–3", "art. 19c ust. 2", "art. 19h ust. 2"]


@pytest.mark.parametrize("text, lease, article, page", [
    ("Wynajmujący może podwyższyć czynsz z dwumiesięcznym wypowiedzeniem.", STD, "art. 8a ust. 1–3", 7),
    ("Czynsz może być podwyższany raz na kwartał.", STD, "art. 9 ust. 1b", 8),
    ("Wynajmujący może podwyższyć czynsz w każdym czasie.", OKA, "art. 19c ust. 2", 12),
    ("Wynajmujący może podwyższyć czynsz w każdym czasie.", INS, "art. 19h ust. 2", 13),
])
def test_citations(text, lease, article, page):
    [finding] = check(text, lease)
    assert finding.sources[0].article == article and finding.sources[0].url.endswith(f"#page={page}")
    assert finding.question and finding.sources[0].review_status == "not reviewed by a lawyer"


def test_notice_written_in_the_next_sentence_is_found():
    text = "2. Wynajmujący może podwyższyć czynsz. 3. Termin wypowiedzenia wysokości czynszu wynosi 3 miesiące."
    assert found(text) == {"R3": OK}


@pytest.mark.parametrize("text, want", [  # gaps found on real leases and court rulings
    ("Wynajmujący może dokonać rewaloryzacji czynszu o wskaźnik inflacji.", {"R3-indexation": CHECK}),
    ("Wynajmujący zastrzega możliwość zwaloryzowania czynszu o wysokość inflacji.", {"R3-indexation": CHECK}),
    ("Stawka czynszu może podlegać zmianie w trakcie umowy.", {"R3": CHECK}),
    ("Wynajmujący ma prawo zmiany wysokości czynszu nie częściej niż raz w roku.", {"R3": CHECK}),
    ("Czynsz będzie podwyższany o wskaźnik inflacji, a kaucja wynosi 4 000 zł.", {"R3-indexation": CHECK}),
    ("O podwyżce czynszu na trzy miesiące naprzód Wynajmujący zawiadomi drogą mailową.", {"R3-form": CONFLICT}),
    ("Wynajmujący może podwyższyć czynsz:\na) z 3-miesięcznym okresem wypowiedzenia na piśmie,\nb) na koniec miesiąca.", {"R3": OK}),
    ("Wynajmujący zrzeka się prawa do podwyższenia czynszu.", {}),
    # Missed in the unseen rulings:
    ("Czynsz będzie waloryzowany corocznie o wskaźnik inflacji, co nie wymaga aneksu.", {"R3-indexation": CHECK}),
    ("Czynsz będzie corocznie waloryzowany o wskaźnik GUS, niezależnie od prawa z art. 685(1) k.c.", {"R3-indexation": CHECK}),
    ("Stawka czynszu może zostać zmieniona, o czym Wynajmujący poinformuje w adnotacji na fakturze.", {"R3": CHECK}),
    ("Stawki czynszu są ustalane i zmieniane przez Radę Gminy.", {"R3": CHECK}),
    ("Zmiana stawki czynszu wymaga trzymiesięcznego wypowiedzenia, a zmiana opłat za wodę nie wymaga aneksu.", {"R3": OK}),
    # Wrong warnings on fair practice clauses, mostly about indexing the deposit:
    ("Zwraca ją w terminie miesiąca od opróżnienia mieszkania, powiększoną o waloryzację wynikającą ze wzrostu czynszu.", {}),
    ("Pozostałą sumę przekazuje w ciągu miesiąca, z waloryzacją liczoną według aktualnego czynszu.", {}),
    ("Rozliczenie polega na odjęciu niezapłaconego czynszu i mediów od kwoty zwaloryzowanej.", {}),
    ("Wypłata zwaloryzowanej kwoty, po odjęciu czynszu i opłat, przypada w ciągu miesiąca.", {}),
    ("Kwota wraca do najemcy po waloryzacji według czynszu obowiązującego w miesiącu zwrotu.", {}),
    ("Podwyżka czynszu nie wymaga dopłaty do kaucji, a przy zwrocie uwzględnia się jej waloryzację.", {}),
    ("Podwyżka czynszu nie zmienia wysokości złożonego zabezpieczenia.", {}),
    ("Czynsz za dany miesiąc nie ulega zmianie, a Właściciel może ponowić prośbę pocztą elektroniczną.", {}),
    ("Towarzystwo aktualizuje je po każdej zmianie stawki czynszu.", {}),
    ("Remont ścian nie uprawnia do podwyższenia czynszu.", {}),
    ("Należy się kwota równa czynszowi z ostatniego miesiąca, bez podwyżek i kar.", {}),
    ("Wynajmujący może zmienić opłaty eksploatacyjne, gdy administracja zmieni wysokość czynszu.", {}),
])
def test_wordings_from_real_texts(text, want):
    assert found(text) == want


def test_one_good_clause_does_not_hide_a_bad_one():
    text = ("Wynajmujący może podwyższyć czynsz z trzymiesięcznym wypowiedzeniem. "
            "W sezonie Wynajmujący może podwyższyć czynsz z miesięcznym wypowiedzeniem.")
    [finding] = check(text)
    assert finding.status is CONFLICT and "miesięcznym wypowiedzeniem" in finding.quotes[0]
    assert "sezonie" in finding.quotes[0] and quote_in_contract(finding.quotes[0], text)


def test_quote_survives_line_breaks():
    text = "§ 3. Czynsz\nWynajmujący może podwyższyć\nczynsz z dwumiesięcznym wypowiedzeniem. Koniec."
    [finding] = check(text)
    assert finding.quotes == ("Wynajmujący może podwyższyć czynsz z dwumiesięcznym wypowiedzeniem.",)
