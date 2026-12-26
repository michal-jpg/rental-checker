"""Rule R4: when may the landlord end the lease? See RULES.md.

This rule needs no AI: it finds the clauses that let the landlord end the lease and checks the reasons,
the arrears and the notice. A standard lease allows only the reasons listed in the act.
"""

import re
from decimal import Decimal

from ..model import Finding, Landlord, Lease, Status
from ..verify import NUMBER_WORDS
from .common import KC, KC_PDF, source, type_is_uncertain
from .text import _NUMBER, DAYS, DURATION, STEMS, quote_around, sentences

CHECKED = "2026-12-26"
REASONS_LAW = source("art. 11 ust. 1", 8, "najem zwykły", CHECKED)
NOTICE_LAW = source("art. 11 ust. 2", 9, "najem zwykły", CHECKED)
ARREARS_LAW = source("art. 11 ust. 2 pkt 2", 9, "najem zwykły", CHECKED)
FIXED_TERM_LAW = source("art. 673 § 3", 71, "umowy na czas oznaczony", CHECKED, KC, KC_PDF)
OTHER_TYPES = {
    Lease.OKAZJONALNY: source("art. 19e", 12, "najem okazjonalny", CHECKED),
    Lease.INSTYTUCJONALNY: source("art. 19j", 14, "najem instytucjonalny", CHECKED),
}

WHO = r"(?:wynajmując\w*|właściciel\w*|spółdzielni\w*|każd\w+ ze stron|każd\w+ stron\w*|(?:obie |obu )?stron(?:y|om|a))"
END = r"(?:wypowiedzieć|wypowiadać|rozwiąz(?:ać|ywać))\b"
# "Prawo wypowiedzenia" is a right; "okres wypowiedzenia" is only the notice period.
ENDING = rf"(?:{END}|(?<!okresu )(?<!okres )(?<!terminu )(?<!terminów )(?:wypowiedzeni|rozwiązani)[ae]\b)"
CAN = r"(?<!nie )\b(?:może|mogą|mógł|mogł\w*)"
RIGHT = r"(?:praw[oa]|możliwoś\w+|uprawnieni\w+|uprawnion\w+)"
LEASE = r"(?:umow\w*|najem|stosunek)"
UNPAID = r"(?:zaleg|zwło|opóźni|niewpłac|niezapłac|nieuiszcz|natychmiast)"
_NEAR = r"(?:(?!najemc)[^.;:])"
MAY_END = re.compile("|".join([
    rf"\b{WHO}{_NEAR}{{0,60}}?{CAN}{_NEAR}{{0,90}}?\b{END}",                    # Wynajmujący może wypowiedzieć
    rf"\b{WHO}{_NEAR}{{0,60}}?(?<!nie )\b{RIGHT}{_NEAR}{{0,60}}?\b{ENDING}",         # Wynajmującemu przysługuje prawo wypowiedzenia
    rf"\b{RIGHT} (?:\w+ )?{ENDING}{_NEAR}{{0,40}}?przez {WHO}",                      # prawo wypowiedzenia umowy przez wynajmującego
    rf"\b{LEASE}[^.;:]{{0,40}}?{CAN} {END} {WHO}",                               # Umowę może wypowiedzieć każda ze stron
    # Umowa może zostać wypowiedziana, by the landlord or without saying by whom.
    rf"\b{LEASE}[^.;:]{{0,60}}?{CAN}[^.;:]{{0,30}}?(?:wypowiedzian|rozwiązan)\w*(?!{_NEAR}{{0,40}}przez najemc)",
    rf"\b(?:rozwiązanie|wypowiedzenie) {LEASE} może nastąpić(?!{_NEAR}{{0,40}}przez najemc)",
    rf"\b{LEASE} (?:\w+ ){{0,2}}?(?:podlega|ulega|ulegnie) rozwiązaniu(?=[^.]{{0,160}}{UNPAID})",  # ends by itself
]), re.I)
# The rent, an agreement of both sides, or false statements in social housing (allowed by another act).
OTHER_TOPIC = re.compile(
    r"wypowi\w*(?: \w+){0,4}? (?:wysokoś|stawk|czynsz)|podwyż\w*(?: \w+){0,2} czynsz|w części dotyczącej|w tym zakresie|porozumieni|"
    r"za zgodą (?:obu|obydwu|stron)|oświadcze\w+ (?:\w+ )?niezgodn|deklaracj", re.I)

REASON = re.compile(r"jeżeli|jeśli|\bgdy|o ile|w przypadk|w razie|w sytuacj|w wypadk|przyczyn|powod|wskutek|"
                    r"\bart\. ?\d|\bustaw|przepis|kodeks|\bgdyby|(?:określon|przewidzian|wskazan)\w+ w|zgodnie z (?:postanowieni|zapis|umow|warunk)|na zasadach", re.I)
NO_REASON = re.compile(r"bez (?:podani\w*|podawani\w*|wskaz\w*)(?: \w+)? (?:przyczyn|powod)|"
                       r"z (?:jakiejkolwiek|dowolnej|jakichkolwiek) przyczyn", re.I)

ARREARS = re.compile(r"\bzaleg\w*|\bzwło\w*|opóźni\w*|nie (?:płaci|uiści|uiszcza|zapłaci)\w*|"
                     r"\b(?:niewpłac|niezapłac|nieuiszcz)\w*|\bbrak\w* (?:opłat|zapłat|wpłat|płatnoś)\w*", re.I)
MONEY = re.compile(r"czynsz|opłat|płatnoś|należnoś|zapłat|wpłat", re.I)
LATE = re.compile(
    rf"\b(?:za|przez|o|ponad|powyżej|niż|najmniej|przynajmniej|minimum|okres|przekracza\w*)\s+(?:kolejn\w+\s+)?(?P<number>{_NUMBER})\s*(?:\([^)]*\)\s*)?"
    r"(?:pełn\w+\s+|pełen\s+)?(?:(?:miesięczn\w+|kolejn\w+)\s+)?(?:(?P<period>okres\w*|miesi\w+)|(?P<day>dni\w*|dzień)|(?P<week>tygodni\w*|tydzień))", re.I)
WARNED = re.compile(r"uprzedz|upomni|wezwa|dodatkow\w+", re.I)

AT_ONCE = re.compile(r"natychmiast|bez (?:\w+ )?(?:okres\w* |termin\w* )?wypowiedzeni", re.I)
BEFORE_NOTICE = re.compile(r"(?:okres\w*|termin\w*) wypowiedzenia(?: wynosi)?\s*$", re.I)
AFTER_NOTICE = re.compile(r"^\s*(?:okres\w* |termin\w* )?(?:wypowiedz|wyprzedz|uprzedz|naprzód)", re.I)
LOST_FLAT = re.compile(r"art\. ?19[ad]", re.I)  # art. 19d ust. 5: seven days are allowed

SALE = re.compile(r"sprzeda\w*|\bzbyci\w*|zmian\w* właściciel\w*", re.I)
VAGUE = re.compile(r"ważn\w+ (?:przyczyn|powod)\w*|potrzeb\w* własn\w*|własn\w+ potrzeb\w*", re.I)
BREACH = re.compile(r"(?:narusz|nie przestrzeg|nieprzestrzeg|nie wywiąz|niewywiąz|nie stosuj|niestosow)\w*"
                    r"[^.;]{0,60}?(?:postanowie|umow|regulamin|obowiąz)\w*", re.I)

Clause = list[str]  # the sentence that lets the landlord end the lease, then the points of its list


def _clauses(text: str) -> list[Clause]:
    parts, found = sentences(text), []
    for index, sentence in enumerate(parts):
        if not MAY_END.search(sentence):
            continue
        clause = [sentence]
        if sentence.endswith(":"):
            for point in parts[index + 1: index + 13]:
                if len(clause) > 1 and not point[:1].islower() and not clause[-1].endswith((";", ",")):
                    break
                clause.append(point)
        if not OTHER_TOPIC.search(" ".join(clause)):
            found.append(clause)
    return found


def _quotes(clause: Clause, pattern: re.Pattern) -> tuple[str, ...]:
    """The sentence that gives the right, and the point of the list where the pattern is."""
    lead = quote_around(clause[0], MAY_END.search(clause[0]))
    if (match := pattern.search(clause[0])):
        return (quote_around(clause[0], match),)
    points = [quote_around(point, match) for point in clause[1:] if (match := pattern.search(point))]
    return (lead, *points)


def _short_notice(clause: Clause) -> re.Pattern | None:
    whole = " ".join(clause)
    if AT_ONCE.search(whole):
        return AT_ONCE
    for match in DURATION.finditer(clause[0]):
        if AFTER_NOTICE.search(clause[0][match.end():]) or BEFORE_NOTICE.search(clause[0][: match.start()]):
            unit = next(u for u in DAYS if match[u])
            number = match["number"]
            size = STEMS[match["stem"].lower()] if match["stem"] else (
                NUMBER_WORDS.get(number.lower(), 0) or Decimal(number)) if number else 1
            if size * DAYS[unit] < 28:
                return re.compile(re.escape(match[0]))
    return None


def _arrears(clause: Clause) -> Status | None:
    """CONFLICT: too few unpaid periods. CHECK: the number or the written warning is not stated."""
    points = [p for p in clause if ARREARS.search(p) and MONEY.search(p)]
    if not points:
        return None
    enough = False
    for point in points:
        # Usually "zalega za dwa okresy", sometimes "przez dwa okresy zalega".
        start = ARREARS.search(point).start()
        match = LATE.search(point, start) or LATE.search(point[:start])
        if not match:
            return Status.CHECK
        number = Decimal(NUMBER_WORDS.get(match["number"].lower(), 0) or match["number"])
        periods = number if match["period"] else number * (7 if match["week"] else 1) / 30
        if periods < 3:
            return Status.CONFLICT
        enough = True
    return None if enough and WARNED.search(" ".join(points)) else Status.CHECK


def check_termination(text: str, lease: Lease, landlord: Landlord) -> list[Finding]:
    clauses = _clauses(text)
    if not clauses:
        return []
    uncertain = type_is_uncertain(lease, landlord)
    standard = lease is Lease.STANDARD
    conflict = Status.CONFLICT if standard and not uncertain else Status.CHECK
    others = tuple(OTHER_TYPES.values()) if uncertain else () if standard else (OTHER_TYPES[lease],)
    note = "" if standard else (" W najmie okazjonalnym i instytucjonalnym nie jest pewne, czy umowa może "
                                "dodać własne powody albo skrócić terminy.")
    problems: dict[tuple[str, Status], list[str]] = {}

    def add(rule_id: str, status: Status, quotes: tuple[str, ...]):
        problems.setdefault((rule_id, status), []).extend(quotes)

    for clause in clauses:
        whole = " ".join(clause)
        if NO_REASON.search(whole) or not REASON.search(whole):
            # Okazjonalny and instytucjonalny are always for a fixed term, so they need named cases too.
            add("R4", Status.CHECK if uncertain else Status.CONFLICT, _quotes(clause, NO_REASON)[:1])
            continue
        if arrears := _arrears(clause):
            add("R4-arrears", conflict if arrears is Status.CONFLICT else arrears, _quotes(clause, ARREARS))
        if (short := _short_notice(clause)) and (standard or not LOST_FLAT.search(whole)):
            add("R4-notice", conflict, _quotes(clause, short))
        if SALE.search(whole):
            add("R4-grounds", conflict, _quotes(clause, SALE))
        elif VAGUE.search(whole):
            add("R4-grounds", Status.CHECK, _quotes(clause, VAGUE))
        elif BREACH.search(whole) and not WARNED.search(whole):
            add("R4-grounds", Status.CHECK, _quotes(clause, BREACH))

    if not problems:
        leads = tuple(dict.fromkeys(quote_around(c[0], MAY_END.search(c[0])) for c in clauses))
        return [Finding("R4", "Wypowiedzenie przez wynajmującego", Status.NO_PROBLEM,
                        "Umowa podaje powody, z których wynajmujący może ją zakończyć. Nie znaleźliśmy wśród nich "
                        "powodów, które sprawdza ta reguła, ale przeczytaj je sam(a).",
                        (REASONS_LAW,) if standard else (FIXED_TERM_LAW, *others), leads)]

    findings = []
    for (rule_id, status), quotes in problems.items():
        title, why, law, question = _TEXTS[rule_id, status is Status.CONFLICT or rule_id != "R4-arrears"]
        if rule_id == "R4":
            sources = (REASONS_LAW,) if standard else (REASONS_LAW, FIXED_TERM_LAW) if uncertain else (FIXED_TERM_LAW,)
            why = why + (_FREE_STANDARD if standard else _FREE_UNSURE if uncertain else _FREE_FIXED)
        else:
            sources, why = (law, *others), why + note
        findings.append(Finding(rule_id, title, status, why, sources, tuple(dict.fromkeys(quotes)), question))
    # One finding per topic: a clear problem hides the softer note about the same topic.
    clear = {f.rule_id for f in findings if f.status is Status.CONFLICT}
    return [f for f in findings if f.status is Status.CONFLICT or f.rule_id not in clear]


_FREE_STANDARD = ("W najmie zwykłym wynajmujący może wypowiedzieć umowę tylko z powodów wymienionych w ustawie, na piśmie "
                  "i z podaniem przyczyny.")
_FREE_FIXED = "Umowę na czas oznaczony można wypowiedzieć tylko w przypadkach, które są w niej wymienione."
_FREE_UNSURE = ("W najmie zwykłym powody wymienia ustawa. W najmie okazjonalnym i instytucjonalnym muszą być wymienione "
                "w umowie.")
_ARREARS_RULE = ("Ustawa wymaga zaległości za co najmniej 3 pełne okresy płatności, pisemnego uprzedzenia i dodatkowego "
                 "miesiąca na zapłatę.")
_ASK_ARREARS = ("Czy możemy zapisać, że wypowiedzenie za zaległości wymaga 3 pełnych okresów płatności, pisemnego "
                "uprzedzenia i dodatkowego miesiąca na zapłatę?")
_TEXTS = {
    ("R4", True): ("Wypowiedzenie bez powodu", "Umowa pozwala wynajmującemu zakończyć najem bez podania powodu. ", None,
                   "Czy możemy wymienić w umowie konkretne powody, z których może ją Pan/Pani wypowiedzieć?"),
    ("R4-arrears", True): ("Wypowiedzenie za zaległości", "Umowa pozwala wypowiedzieć najem przy mniejszej zaległości, "
                           f"niż wymaga ustawa. {_ARREARS_RULE}", ARREARS_LAW, _ASK_ARREARS),
    ("R4-arrears", False): ("Wypowiedzenie za zaległości", "Zapis o zaległościach nie podaje wszystkich warunków z "
                            f"ustawy albo podaje je inaczej. {_ARREARS_RULE}", ARREARS_LAW, _ASK_ARREARS),
    ("R4-notice", True): ("Termin wypowiedzenia przez wynajmującego", "Umowa pozwala wynajmującemu zakończyć najem od "
                          "razu albo z terminem krótszym niż miesiąc. Ustawa wymaga wypowiedzenia co najmniej na "
                          "miesiąc naprzód, na koniec miesiąca.", NOTICE_LAW,
                          "Czy możemy zapisać co najmniej miesięczny termin wypowiedzenia, na koniec miesiąca?"),
    ("R4-grounds", True): ("Powody wypowiedzenia", "Umowa podaje powód, którego nie ma w ustawie albo który jest bardzo "
                           "ogólny. W najmie zwykłym liczą się tylko powody wymienione w ustawie.", REASONS_LAW,
                           "Czy możemy zastąpić ten zapis konkretnymi powodami z art. 11 ustawy o ochronie praw lokatorów?"),
}
