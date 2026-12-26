"""R5: essentials that are missing. No AI: code looks for each one in the contract text.

"Not found" is weaker than "not there": an attachment can be a separate file, and a lease can use words we don't
know. So the texts say "nie znaleźliśmy w tym pliku", and good advice is kept apart from what the law asks for.
"""

import re
from collections.abc import Iterable
from datetime import date

from ..model import Finding, Landlord, Lease, Status
from ..verify import NUMBER_WORDS
from .common import KC, KC_PDF, source, type_is_uncertain
from .text import quote_around, sentences

DATE_CHECKED = "2026-12-26"
CORE_LAW = source("art. 659 § 1", 69, "każda umowa najmu", DATE_CHECKED, KC, KC_PDF)
OKAZ_LAW = source("art. 19a ust. 1", 11, "najem okazjonalny", DATE_CHECKED)
INST_LAW = source("art. 19f ust. 1", 13, "najem instytucjonalny", DATE_CHECKED)
INST_TERM_LAW = source("art. 19f ust. 2", 13, "najem instytucjonalny", DATE_CHECKED)
OKAZ_PAPERS_LAW = source("art. 19a ust. 2", 11, "najem okazjonalny", DATE_CHECKED)
INST_PAPERS_LAW = source("art. 19f ust. 3", 13, "najem instytucjonalny", DATE_CHECKED)
PROTOCOL_LAW = source("art. 6c", 5, "najem zwykły", DATE_CHECKED)
OPT_OUT_LAW = source("art. 6f", 5, "umowy poza mieszkaniami gminnymi", DATE_CHECKED)


def _re(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


BLANK = r"[.…_\s\[\]]{3,}"
DEPOSIT = _re(r"kaucj")
LANDLORD = _re(r"wynajmując|właściciel|spółk|gmin|uniwersytet|uczelni|zarządc")
TENANT = _re(r"najemc|lokator|student|mieszkańc")
DWELLING = _re(r"\b(?:lokal|mieszkani[aeu]\b|pok[oó]j|dom(?:u|em|ek)?\b|budyn)")
LOCATED = _re(r"położon|znajduj|zlokalizowan|usytuowan|\[ADRES\]|\bul\.|ulic|\badres|\bnr\b|numer|powierzchni")
RENT = _re(r"czynsz|\b(?:opłat|należnoś|odpłatnoś)\w*(?:\s\w+){0,3}\s(?:za|z tytułu)\s(?:\w+\s){0,2}"
           r"(?:naj[me]|pok[oó]j|lokal|mieszkani|miejsc|zakwaterowani)")
MONEY = _re(r"zł|\bpln")
PLAIN_SUM = _re(r"^[^.;]{0,60}(?:kwo[ct]\w+|wysokoś\w+|wynosi)\s+\d[\d ]{2,}")  # no currency
NUMBER_BEFORE = _re(r"\d[\d .,-]*(?:\([^)]*\)\s*)?$")
OTHER_MONEY = _re(r"\bkar(?:a|ę|y|ą)\b|odset|depozyt|odszkodow|zaległ")
STATES_RENT = _re(r"(?:czynsz|opłat)[^.;]{0,60}(?:wynosi|wysokoś|kwo[ct]|ustal|stawk)|"
                  r"(?:wysokoś|kwo[ct]|ustal|cennik|stawk)[^.;]{0,60}czynsz")

INDEFINITE = _re(r"(?:na\s+czas\s+|/\s*(?:\d\s*)?)nie(?:oznacz|okreś)\w+")
FIXED = _re(r"na\s+czas\s+(?:oznacz|okreś)\w+|na\s+(?:okres|czas)\s+(?:od\b|\d|"
            + "|".join(NUMBER_WORDS) + r")|obowiązuj\w+\s+od\b[^;]{3,60}\bdo\b|\bod\s+dnia\b[^;]{3,60}\bdo\s+dnia\b|"
            r"zawart\w*\s+na\s+okres\b|w\s+dniach\s+od\b")
NOT_THE_TERM = _re(r"przedłuż|poczytuj|przekszta|po\s+upływie|uważa\s+się|wypowie|rozwiąz")
YEARS = _re(rf"\b(\d{{1,2}}|{'|'.join(NUMBER_WORDS)})\s*(?:\([^)]*\)\s*)?lat\b")
UP_TO = _re(r"(?:nie\s+dłu\w+(?:\s+niż)?|maksymaln\w+|do)\s*$")
MONTHS = ["styczni", "lut", "mar", "kwie", "maj", "czerw", "lip", "sierp", "wrze", "paźdz", "listop", "grud"]
DAY = _re(rf"\b(\d{{1,2}})(?:\.(\d{{1,2}})\.|\s+({'|'.join(MONTHS)})\w*\s+)(\d{{4}})")

DEED = _re(r"akt\w*\s+notarialn|notarialn\w+\s+(?:poświadcz\w+\s+)?(?:oświadczeni|akt)|oświadczeni\w+\s+notarialn|"
           r"form\w+\s+notarialn|\b777\b")
ENFORCEMENT = _re(r"egzekucj|opróżni|poddani|oświadczeni|najemc|19\s?[af]\b")
NOT_THE_DEED = _re(r"księg\w+\s+wieczyst|własnoś|naby(?:ci|ł)")
OTHER_FLAT = _re(r"lokal\w*[^.;]{0,80}\b(?:w|do)\s+któr\w+[^.;]{0,60}(?:zamieszka|przeprowadz|wyprowadz|przenie)|"
                 r"(?:przeprowadz|wyprowadz)\w+\s+się\s+do\s+lokal|"
                 r"wskaz\w+[^.;]{0,40}\binn\w+\s+lokal|\binn\w+\s+lokal\w*[^.;]{0,80}zamieszka")
FLAT_LOST = _re(r"utra[tc]|21\s+(?:\([^)]*\)\s*)?dni|o\s+tym\s+zdarzeniu")
CONSENT = _re(r"(?=.*(?:właściciel|tytuł\w*\s+prawn))(?=.*(?:oświadczeni|wyraż))(?=.*\bzgod)(?=.*zamieszka)|"
              r"oświadczeni\w+\s+(?:właściciel|osob)\w*[^.;]{0,60}(?:w|do)\s+któr\w+")
WITHOUT_CONSENT = _re(r"\bbez\s+(?:\w+\s+)?zgod")

RUNS_RENTAL = _re(r"(?P<no>\bnie\s*)?prowadz\w+\s+(?:\w+\s+)?działalnoś\w+(?:\s+gospodarcz\w+)?[^.;]{0,40}"
                  r"(?:naj\w+|wynaj\w+)\s+lokal")
SIDE = _re(r"(?P<landlord>wynajmując|właściciel)|najemc")

PROTOCOL = _re(r"protok[oó][łl]|protokolar")
AT_THE_END = _re(r"odbior|odbiór|zwro[ct]|wygaś|zakończ|opróżni")
AT_THE_START = _re(r"wydani|przekaz|zdawczo|przeję|załącz")
PAYS = _re(r"świadczeni|płat|płac|uiszcz|czynsz")
PAY_DAY = _re(rf"z\s+(?:góry|dołu)|do\s+(?:dnia\s+)?(?:\d|{BLANK})[^,;]{{0,20}}(?:dnia|każdego|miesi)|do\s+dnia|"
              r"dni[au]\s+każdego|termin\w*\s+płatnoś|płatn\w+[^.;]{0,120}\bw\s+terminie")
HOW_PAID = _re(r"rachun\w+\s+bankow|\bkont(?:o|a|em|u)\b|przelew|gotówk|\[NUMER KONTA\]|rachun\w+\s+(?:wynajm|nr)")
METERS = _re(r"(?:stan\w*|odczyt\w*|wskaza\w*)\s+(?:\w+\s+){0,2}?(?:licznik|wodomierz)")
BILLED_BY = _re(r"(?:według|wg\.?|podstawie|zgodnie\s+z|oparciu\s+o)\s+(?:\w+\s+){0,2}$")
EQUIPMENT = _re(r"(?=.*(?:wyposaż\w*(?!\w*\s+techniczn)|mebl|sprzęt))(?=.*(?:\blist|\bspis|wykaz|załącz|protok|następując|składa|:))")
BILLS = _re(r"(?=.*(?:energi|prąd|\bgaz|\bwod[yęa]\b|\bmedi[aó]|ogrzewan|śmiec|odpad|eksploatac|administracyj|"
            r"niezależn\w+\s+od))(?=.*(?:opłat|koszt|pokry|ponos|rachun|rozlicz|płac|uiszcz))")


def _any(pattern: re.Pattern, parts: Iterable[str]) -> bool:
    return any(pattern.search(part) for part in parts)


def _listed(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} i {items[-1]}"


def _has_rent_amount(part: str) -> bool:
    """Is the first sum after the word "czynsz" (or just before it) a number, not a blank?"""
    if OTHER_MONEY.search(part):
        return False
    for rent in RENT.finditer(part):
        after = MONEY.search(part, rent.end())
        if after and after.start() - rent.end() < 160 and NUMBER_BEFORE.search(part[rent.end():after.start()]):
            return True
        if PLAIN_SUM.search(part[rent.end():]):
            return True
        before = [m for m in MONEY.finditer(part, 0, rent.start()) if rent.start() - m.end() < 80]
        if before and NUMBER_BEFORE.search(part[:before[-1].start()]):
            return True
    return False


def _core(parts: list[str]) -> list[Finding]:
    not_deposit = [p for p in parts if not DEPOSIT.search(p)]
    about_rent = [p for p in not_deposit if RENT.search(p)]
    # "Czynsz" can be only the heading, with the sum in the next sentence.
    under_heading = [f"{a} {b}" for a, b in zip(parts, parts[1:])
                     if len(a) < 40 and RENT.search(a) and not DEPOSIT.search(a + b)]
    missing = []
    if not (_any(LANDLORD, parts) and _any(TENANT, parts)):
        missing.append("strony umowy (wynajmujący i najemca)")
    if not any(DWELLING.search(p) and LOCATED.search(p) for p in parts):
        missing.append("lokal, którego dotyczy umowa")
    if not about_rent:
        missing.append("czynsz")
    found = []
    if missing:
        found.append(Finding(
            "R5", "Podstawowe elementy umowy", Status.MISSING,
            f"Nie znaleźliśmy w tym pliku: {_listed(missing)}. Bez tego nie wiadomo, na co się umawiacie. Sprawdź, czy "
            "to cała umowa.", (CORE_LAW,), question=f"Czy możemy dopisać do umowy: {_listed(missing)}?"))
    if about_rent and not any(map(_has_rent_amount, about_rent + under_heading)):
        clause = next((p for p in about_rent if STATES_RENT.search(p)), max(about_rent, key=len))
        found.append(Finding(
            "R5-rent", "Kwota czynszu", Status.CHECK,
            "Umowa mówi o czynszu, ale nie znaleźliśmy jego kwoty. Może być pustym polem albo w osobnym dokumencie. "
            "Nie podpisuj umowy z pustym miejscem na kwotę.", (CORE_LAW,), (quote_around(clause, RENT.search(clause)),),
            "Czy możemy wpisać do umowy dokładną kwotę czynszu?"))
    return found


def _over_ten_years(clause: str) -> bool:
    for match in YEARS.finditer(clause):
        number = NUMBER_WORDS.get(match[1].lower()) or match[1]
        if int(number) > 10 and not UP_TO.search(clause[:match.start()]):
            return True
    days = []
    for d, month, name, year in DAY.findall(clause):
        number = int(month) if month else next(i for i, m in enumerate(MONTHS, 1) if name.lower() == m)
        days.append((int(year), number, int(d)))
    return len(days) >= 2 and days[1] > (days[0][0] + 10, *days[0][1:])


def _term(parts: list[str], lease: Lease, uncertain: bool) -> list[Finding]:
    def stated(pattern: re.Pattern) -> list[str]:
        return [p for p in parts if (m := pattern.search(p)) and not NOT_THE_TERM.search(p[:m.start()])]

    law = OKAZ_LAW if lease is Lease.OKAZJONALNY else INST_TERM_LAW
    limit = ", nie dłuższy niż 10 lat" if lease is Lease.OKAZJONALNY else ""
    needs = f"Ten rodzaj najmu zawiera się na czas oznaczony{limit}."
    ask = "Czy możemy wpisać do umowy datę rozpoczęcia i zakończenia najmu?"
    fixed, indefinite = stated(FIXED), stated(INDEFINITE)
    title, conflict = "Czas trwania umowy", Status.CHECK if uncertain else Status.CONFLICT
    if indefinite:
        both = f"Umowa mówi i o czasie oznaczonym, i o nieoznaczonym. {needs}"
        return [Finding("R5-term", title, Status.CHECK if fixed else conflict,
                        both if fixed else f"Umowa jest na czas nieoznaczony. {needs}", (law,),
                        (quote_around(indefinite[0], INDEFINITE.search(indefinite[0])),), ask)]
    if not fixed:
        return [Finding("R5-term", title, Status.MISSING,
                        f"Nie znaleźliśmy w tym pliku, na jak długo jest umowa. {needs}", (law,), question=ask)]
    if limit and (long := [p for p in fixed if _over_ten_years(p)]):
        return [Finding("R5-term", title, conflict, f"Umowa jest na dłużej niż 10 lat. {needs}", (law,),
                        (quote_around(long[0], FIXED.search(long[0])),),
                        "Czy możemy skrócić umowę do najwyżej 10 lat?")]
    return []


def _attachments(parts: list[str], lease: Lease) -> list[Finding]:
    missing = []
    if not any(DEED.search(p) and ENFORCEMENT.search(p) and not NOT_THE_DEED.search(p) for p in parts):
        missing.append("oświadczenia najemcy w formie aktu notarialnego o poddaniu się egzekucji")
    if lease is Lease.OKAZJONALNY:
        if not any(OTHER_FLAT.search(p) and not FLAT_LOST.search(p) for p in parts):
            missing.append("wskazania innego lokalu, w którym najemca mógłby zamieszkać")
        if not any(CONSENT.search(p) and not FLAT_LOST.search(p) and not WITHOUT_CONSENT.search(p) for p in parts):
            missing.append("oświadczenia o zgodzie właściciela tamtego lokalu")
    if not missing:
        return []
    return [Finding(
        "R5-attachments", "Załączniki do umowy", Status.MISSING,
        f"Nie znaleźliśmy w tym pliku: {_listed(missing)}. Ustawa każe dołączyć to do umowy tego rodzaju. "
        "Załącznik może być osobnym plikiem, więc zapytaj o niego przed podpisaniem.",
        (OKAZ_PAPERS_LAW if lease is Lease.OKAZJONALNY else INST_PAPERS_LAW,),
        question="Jakie załączniki będą dołączone do umowy i kto pokrywa koszt notariusza?")]


def _landlord(parts: list[str], lease: Lease, uncertain: bool) -> list[Finding]:
    okaz = lease is Lease.OKAZJONALNY
    law = OKAZ_LAW if okaz else INST_LAW
    needs = ("Najem okazjonalny jest dla właściciela, który jest osobą fizyczną i nie prowadzi działalności w zakresie "
             "wynajmowania lokali." if okaz else
             "Najem instytucjonalny jest dla wynajmującego, który prowadzi działalność w zakresie wynajmowania lokali.")
    ask = "Czy prowadzi Pan/Pani działalność w zakresie wynajmowania lokali i jaki to ma być rodzaj najmu?"
    title = "Wynajmujący a rodzaj najmu"
    for part in parts:
        for match in RUNS_RENTAL.finditer(part):
            sides = list(SIDE.finditer(part, 0, match.start()))
            if sides and sides[-1]["landlord"] and bool(match["no"]) is not okaz:
                return [Finding("R5-landlord", title, Status.CONFLICT,
                                f"Opis wynajmującego w umowie nie pasuje do rodzaju najmu. {needs}", (law,),
                                (quote_around(part, match),), ask)]
    if uncertain:
        return [Finding("R5-landlord", title, Status.CHECK,
                        f"Wybrany rodzaj najmu nie pasuje do wybranego wynajmującego. {needs}", (law,), question=ask)]
    return []


def _practice(parts: list[str]) -> list[Finding]:
    paying = [p for p in parts if PAYS.search(p) and not DEPOSIT.search(p)]
    checks = [
        (_any(PAY_DAY, paying), "termin płatności czynszu"),
        (_any(HOW_PAID, paying), "sposób płatności, na przykład numer konta"),
        (any(not BILLED_BY.search(p[:m.start()]) for p in parts for m in METERS.finditer(p)),
         "stan liczników w dniu wydania lokalu"),
        (_any(EQUIPMENT, parts), "lista wyposażenia"),
        (_any(BILLS, parts), "kto płaci rachunki, na przykład za prąd i wodę"),
    ]
    missing = [name for present, name in checks if not present]
    if not missing:
        return []
    return [Finding(
        "R5-practice", "Co jeszcze warto zapisać", Status.PRACTICE,
        f"Nie znaleźliśmy w tym pliku: {'; '.join(missing)}. Prawo tego nie wymaga, ale taki zapis pomaga uniknąć sporów.",
        (), question=f"Czy możemy dopisać do umowy: {'; '.join(missing)}?")]


def check_essentials(text: str, lease: Lease, landlord: Landlord) -> list[Finding]:
    parts = sentences(text)
    uncertain = type_is_uncertain(lease, landlord)
    found = _core(parts)
    if lease in (Lease.OKAZJONALNY, Lease.INSTYTUCJONALNY):
        found += _term(parts, lease, uncertain) + _attachments(parts, lease) + _landlord(parts, lease, uncertain)
    if lease is Lease.STANDARD and not any(
            PROTOCOL.search(p) and (AT_THE_START.search(p) or not AT_THE_END.search(p)) for p in parts):
        found.append(Finding(
            "R5-protocol", "Protokół zdawczo-odbiorczy", Status.MISSING,
            "Nie znaleźliśmy w tym pliku wzmianki o protokole. Według ustawy strony spisują stan lokalu przed jego "
            "wydaniem, ale umowa może to ustalić inaczej. Protokół chroni kaucję: pokazuje, co było zniszczone wcześniej.",
            (PROTOCOL_LAW, OPT_OUT_LAW),
            question="Czy przy wydaniu lokalu spiszemy protokół ze stanem mieszkania i zdjęciami?"))
    if not found:
        found.append(Finding("R5", "Podstawowe elementy umowy", Status.NO_PROBLEM,
                             "Znaleźliśmy strony, lokal, czynsz i inne elementy, których szuka ta reguła. Nie "
                             "sprawdzamy, czy dane są prawdziwe.", (CORE_LAW,)))
    return found + _practice(parts)
