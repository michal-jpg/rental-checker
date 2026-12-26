"""Rule R3: how may the landlord raise the rent? See RULES.md.

This rule needs no AI: it finds the sentences about raising the rent and reads the notice period, how often,
and the form. A standard lease must follow the act. In the other two types only the contract decides.
"""

import re
from decimal import Decimal

from ..model import Finding, Landlord, Lease, Status
from ..verify import NUMBER_WORDS
from .common import source, type_is_uncertain
from .text import quote_around, sentences

CHECKED = "2026-12-26"
NOTICE_LAW = source("art. 8a ust. 1–3", 7, "najem zwykły", CHECKED)
FREQUENCY_LAW = source("art. 9 ust. 1b", 8, "najem zwykły", CHECKED)
CONTRACT_DECIDES = {
    Lease.OKAZJONALNY: source("art. 19c ust. 2", 12, "najem okazjonalny", CHECKED),
    Lease.INSTYTUCJONALNY: source("art. 19h ust. 2", 13, "najem instytucjonalny", CHECKED),
}

UP = r"(?:podwyż|podwyższ|zwiększ|wzro[sś])\w*"
CHANGE = r"(?:zmian|zmieni)\w*"
INDEX = r"(?:(?:re|z)?walory|indeks)\w*"
RENT = r"czynsz\w*"
ABOUT = re.compile(
    rf"\b{UP}[^.;]{{0,60}}?\b{RENT}|\b{RENT}[^.;]{{0,60}}?\b(?:{UP}|{INDEX}|(?:ulec|ulega\w*|podlega\w*|zostać|zostanie) {CHANGE}|zmieniane przez)|\b{INDEX}[^.;]{{0,30}}?\b{RENT}|"
    rf"\b{CHANGE}(?: \w+)?(?: w)?(?: wysokości| wysokość| stawki| stawkę)? {RENT}|"
    rf"\bwypowi\w*[^.;]{{0,60}}?(?:wysokoś\w+|stawk\w+|w części dotyczącej)[^.;,]{{0,20}}?{RENT}", re.I)
# Sentences that mention a rent change but do not say how the landlord may raise the rent.
OTHER_TOPIC = re.compile(
    r"zaleg|zwło|administrac|obniż|nie jest podwyż|bez podwyż|zrzek|"
    # indexing the deposit when it comes back, not the rent
    r"\bzwróc|\bzwrac|\bzwroc|zwrotu|\bwraca|kwot\w* zwaloryzowan|zwaloryzowan\w* kwot|"
    r"waloryzacj\w* (?:\w+ )?(?:według|ze wzrostu) (?:aktualnego )?czynszu|zabezpieczeni|dopłaty do|"
    r"nie (?:zmienia|uprawnia)\b|\bpo (?:każdej )?(?:zmianie|podwyż)|"
    r"odszkodowa|"
    r"\bnie (?:przewiduj|ulega|ulegni|będzie|może zostać|zostanie|podlega)\w*(?! \w* ?(?:częściej|wcześniej))|"
    r"najemc\w* (?:może|mogą|przysługuje|ma prawo)|odmów", re.I)

NO_AMENDMENT = re.compile(r"aneks", re.I)  # says how to record a change, not how the rent may rise
DEPOSIT = re.compile(r"kaucj", re.I)  # only before or inside the match: the next clause may be about the deposit

DAYS = {"day": 1, "week": 7, "month": Decimal(365) / 12}
STEMS = {"jedno": 1, "dwu": 2, "trzy": 3, "cztero": 4, "pięcio": 5, "sześcio": 6, "dziewięcio": 9, "dwunasto": 12,
         "siedmio": 7, "dziesięcio": 10, "czternasto": 14, "trzydziesto": 30}
_NUMBER = rf"(?:\d{{1,3}}|{'|'.join(NUMBER_WORDS)})"
DURATION = re.compile(
    rf"\b(?:(?P<stem>{'|'.join(STEMS)})|(?P<number>{_NUMBER})(?:\s*\([^)]*\))?[\s-]*)?"
    r"(?:(?P<month>miesi(?:ęczn\w+|ąca|ące|ęcy|ąc))|(?P<week>tygodni\w*|tydzień)|(?P<day>dni\w*|dzień))\b", re.I)
OFTEN = re.compile(
    rf"(?:częściej niż|maksymalnie|najwyżej|najczęściej|\braz)\s+(?:raz\s+)?(?:na|w|co)?\s*"
    rf"(?:(?P<number>{_NUMBER})\s+)?(?P<unit>miesi\w+|kwarta\w+|półrocz\w*|pół roku|rok\w*|lat\w*)", re.I)
MONTHS_IN = {"miesi": 1, "kwart": 3, "półro": 6, "pół r": 6, "rok": 12, "roku": 12, "lat": 12, "lata": 12}

NOTICE_WORD = re.compile(r"wypowiedzeni|wypowiada|wypowiedzieć|wyprzedz|uprzedz|naprzód|okres|termin|powiad|poinform|zawiad", re.I)
AT_ONCE = re.compile(r"bez (?:zachowania )?(?:okresu |terminu )?(?:wypowiedzeni|uprzedz|wyprzedz)|natychmiast", re.I)
INFORMAL = re.compile(r"\bustn|telefonicz|\bsms|e-?mail|mailow|drogą elektroniczn|poczt\w+ elektroniczn|komunikator|formie dokumentowej", re.I)
WRITTEN = re.compile(r"pisemn|na piśmie|kwalifikowan", re.I)
INFLATION = re.compile(rf"\b{INDEX}|inflacj|wskaźnik|\bGUS\b|Urzędu Statystycznego", re.I)
# The Civil Code (k.c.) allows one month, so only a reference to another act counts.
STATUTE = re.compile(r"\bart\. \d(?![^.;]{0,20}(?:\bk\. ?c|kodeks))|\bustaw|przepis\w* praw", re.I)
CONDITION = re.compile(r"warunk|przypadk|w razie|jeżeli|jeśli|nie więcej|nieprzekraczaj|\d ?%|procent", re.I)
FREELY = re.compile(r"dowoln|w każdym czasie|w każdej chwili|jednostronn|według (?:swojego |własnego )?uznania", re.I)

LAW = "Według ustawy podwyżka czynszu wymaga pisemnego wypowiedzenia z co najmniej 3-miesięcznym terminem, na koniec miesiąca."


def _notices(sentence: str) -> list[tuple[Decimal, str]]:
    """Notice periods in days, with the words used. Phrases about how often are removed first."""
    found, text = [], OFTEN.sub(" ", sentence)
    for match in DURATION.finditer(text):
        around = text[max(0, match.start() - 60): match.end() + 40]
        unit = next(u for u in DAYS if match[u])
        # "miesięczny" and "miesiąca" alone mean one month, but "koniec miesiąca" is not a period.
        if not match["stem"] and not match["number"]:
            if re.search(r"(?:koniec|końca|końcem|dnia|każdego|kolejnego|następnego)\s*$", text[: match.start()], re.I) \
                    or not re.search(r"(?:miesięczn|tygodniow)", match[0], re.I) \
                    and not re.search(r"(?:w ciągu|w terminie|terminu|okresu|na|z)\s*$", text[: match.start()], re.I):
                continue
        if not NOTICE_WORD.search(around):
            continue
        if match["stem"]:
            number = Decimal(STEMS[match["stem"].lower()])
        elif match["number"]:
            number = Decimal(NUMBER_WORDS.get(match["number"].lower(), 0) or match["number"])
        else:
            number = Decimal(1)
        found.append((number * DAYS[unit], " ".join(match[0].split())))
    return found


def _is_short(days: Decimal) -> bool:
    return days < 89  # three months have 89 to 92 days


def _too_often(sentence: str) -> bool:
    for match in OFTEN.finditer(sentence):
        number = match["number"] or "1"
        number = Decimal(NUMBER_WORDS.get(number.lower(), 0) or number)
        unit = match["unit"].lower()
        if number * next(months for stem, months in MONTHS_IN.items() if unit.startswith(stem)) < 6:
            return True
    return False


def check_rent_increase(text: str, lease: Lease, landlord: Landlord) -> list[Finding]:
    about = []
    parts = sentences(text)
    for sentence, following in zip(parts, [*parts[1:], ""]):
        match = ABOUT.search(sentence)
        if match and NO_AMENDMENT.search(sentence) and not (_notices(sentence) or INFLATION.search(sentence)):
            continue
        if match and not OTHER_TOPIC.search(sentence) and not DEPOSIT.search(sentence[: match.end()]):
            # "The landlord may raise the rent:" continues in the first point of the list.
            whole = f"{sentence} {following}" if sentence.endswith(":") else sentence
            about.append((whole, quote_around(sentence, match)))
    if not about:
        return []
    uncertain = type_is_uncertain(lease, landlord)
    if lease in CONTRACT_DECIDES and not uncertain:
        return [_by_contract(about, lease)]
    return _by_act(about, uncertain)


def _quotes(about: list[tuple[str, str]], test) -> tuple[str, ...]:
    return tuple(dict.fromkeys(quote for sentence, quote in about if test(sentence)))


def _by_contract(about: list[tuple[str, str]], lease: Lease) -> Finding:
    def free(sentence: str) -> bool:
        return bool(FREELY.search(sentence)) and not (CONDITION.search(sentence) or INFLATION.search(sentence))

    def has_terms(sentence: str) -> bool:
        return bool(_notices(sentence) or OFTEN.search(sentence) or any(
            p.search(sentence) for p in (CONDITION, INFLATION, STATUTE)))

    law, title = (CONTRACT_DECIDES[lease],), "Podwyżka czynszu"
    vague = _quotes(about, free) or (() if any(has_terms(s) for s, _ in about) else _quotes(about, bool))
    if vague:
        return Finding("R3", title, Status.CHECK,
                       "Umowa pozwala podwyższyć czynsz, ale nie określa jasno, kiedy i o ile. W tym rodzaju najmu "
                       "czynsz można podwyższyć tylko na warunkach zapisanych w umowie, więc warto je doprecyzować.",
                       law, vague, "Kiedy i o ile najwyżej może wzrosnąć czynsz? Czy możemy zapisać to w umowie?")
    return Finding("R3", title, Status.NO_PROBLEM,
                   "Umowa podaje warunki podwyżki czynszu. W tym rodzaju najmu to umowa o nich decyduje, więc "
                   "sprawdź, czy Ci odpowiadają.", law, _quotes(about, bool))


def _by_act(about: list[tuple[str, str]], uncertain: bool) -> list[Finding]:
    others = tuple(CONTRACT_DECIDES.values()) if uncertain else ()
    conflict = Status.CHECK if uncertain else Status.CONFLICT
    note = " Dotyczy to najmu zwykłego. W najmie okazjonalnym i instytucjonalnym decyduje umowa." if uncertain else ""
    found = []

    def add(rule_id, title, status, why, law, quotes, question=None):
        found.append(Finding(rule_id, title, status, why + note, (law, *others), quotes, question))

    ask = "Czy możemy zapisać, że podwyżka czynszu wymaga pisemnego wypowiedzenia z 3-miesięcznym terminem?"
    short = _quotes(about, lambda s: AT_ONCE.search(s) or any(_is_short(days) for days, _ in _notices(s)))
    often = _quotes(about, _too_often)
    informal = _quotes(about, lambda s: INFORMAL.search(s) and not WRITTEN.search(s))
    indexed = _quotes(about, lambda s: INFLATION.search(s) and not _notices(s) and not STATUTE.search(s))
    fine = _quotes(about, lambda s: _notices(s) or STATUTE.search(s))

    if short:
        add("R3", "Termin podwyżki czynszu", conflict, "Umowa pozwala podwyższyć czynsz z krótszym terminem niż "
            f"w ustawie albo od razu. {LAW}", NOTICE_LAW, short, ask)
    if often:
        add("R3-frequency", "Jak często może rosnąć czynsz", conflict, "Umowa pozwala podwyższać czynsz częściej, niż "
            "dopuszcza ustawa. Między podwyżkami musi minąć co najmniej 6 miesięcy.", FREQUENCY_LAW, often,
            "Czy możemy zapisać, że czynsz może wzrosnąć nie częściej niż co 6 miesięcy?")
    if informal:
        add("R3-form", "Forma podwyżki czynszu", conflict, "Umowa pozwala zawiadomić o podwyżce inaczej niż na piśmie. "
            "Według ustawy wypowiedzenie wysokości czynszu bez formy pisemnej jest nieważne.", NOTICE_LAW, informal, ask)
    if indexed:
        add("R3-indexation", "Automatyczna zmiana czynszu", Status.CHECK, "Czynsz ma się zmieniać według wskaźnika. Nie "
            f"jest pewne, czy w najmie zwykłym może to zastąpić zwykłe wypowiedzenie. {LAW}", NOTICE_LAW, indexed,
            "Czy o każdej zmianie czynszu dostanę pisemne wypowiedzenie z 3-miesięcznym terminem?")
    if not found and fine:
        add("R3", "Termin podwyżki czynszu", Status.NO_PROBLEM,
            "Zapis o podwyżce czynszu podaje termin nie krótszy niż ustawowe 3 miesiące albo odsyła do ustawy.",
            NOTICE_LAW, fine)
    if not found:
        add("R3", "Termin podwyżki czynszu", Status.CHECK, "Umowa pozwala podwyższyć czynsz, ale nie znaleźliśmy "
            f"w niej terminu wypowiedzenia. {LAW}", NOTICE_LAW, _quotes(about, bool), ask)
    return found
