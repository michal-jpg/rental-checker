"""Rule R6: is the tenant charged more than the rent, as a multiple of it? See RULES.md.

This rule needs no AI: it reads the contract text itself. It looks for a multiple of the rent
("300% czynszu", "dwukrotność czynszu") and then at the rest of the sentence, to see what the charge is for.
"""

import re
from decimal import Decimal

from ..model import Finding, Landlord, Lease, Status
from ..verify import MAX_QUOTE
from .common import KC, KC_PDF, multiple, source, type_is_uncertain

CHECKED = "2026-12-26"
OVERSTAY = source("art. 18 ust. 1 i 2", 11, "wszystkie rodzaje najmu", CHECKED)
OVERSTAY_APPLIES = {  # the articles that extend art. 18 to the other lease types
    Lease.OKAZJONALNY: source("art. 19e", 12, "najem okazjonalny", CHECKED),
    Lease.INSTYTUCJONALNY: source("art. 19j", 14, "najem instytucjonalny", CHECKED),
}
PENALTY = source("art. 483 § 1 i art. 484 § 2", 50, "wszystkie rodzaje najmu", CHECKED, act=KC, pdf=KC_PDF)

TIMES = {"półtora": "1.5", "dwuipół": "2.5", "dwu": "2", "trzy": "3", "cztero": "4", "pięcio": "5", "sześcio": "6",
         "siedmio": "7", "ośmio": "8", "dziewięcio": "9", "dziesięcio": "10", "dwunasto": "12"}
DOUBLE = {"podwójn": "2", "potrójn": "3", "poczwórn": "4"}
_TIMES = (rf"(?:(?P<word>{'|'.join(TIMES)})krotn(?!ie\b)\w*|(?P<double>{'|'.join(DOUBLE)})\w*|"
          r"(?<![\d.,/])(?P<digits>\d{1,2})\s?-?\s?krotn(?!ie\b)\w*)")
_PERCENT = r"(?<![\d.,])(?P<percent>\d{1,4}(?:,\d+)?)\s?(?:%|procent\w*)"
RENT = r"(?:czynsz|stawk\w+ (?:najmu|dzienn|dobow))"
# "300% ostatniego czynszu", "dwukrotność miesięcznego czynszu"
MULTIPLE = re.compile(rf"(?:{_PERCENT}|{_TIMES})(?P<gap>[^.;%]{{0,45}}?)\b{RENT}", re.I)
# "czynsz w potrójnej wysokości"
RENT_FIRST = re.compile(rf"\bczynsz\w*[^.;%]{{0,20}}?\bw {_TIMES}\s+wysokości", re.I)
# "czynsz powiększony o 50%"
RENT_PLUS = re.compile(r"\bczynsz\w*[^.;%]{0,20}?(?:powiększon|podwyższon|zwiększon)\w* o (?P<percent>\d{1,4})\s?(?:%|procent)", re.I)

HOME = r"(?:lokal|pomieszcze|mieszkani|przedmiot|pokoj|pokój|kluc)"
STAYS = re.compile(
    r"bez tytułu prawnego|bezumown|(?:zajmowani|korzystani|używani)\w* [^.;]{0,30}\bpo (?:wygaśnięci|zakończeni|rozwiązani|ustani)|pozostawani\w* w (?:lokal|mieszkani|pokoj)|"
    r"\bnie\s?(?:\w+ ){0,3}?(?:opuś|opuszcz|opróżn|wyda|zwróc|zda|przekaż|przekaz)\w*[^.;]{0,60}" + HOME + "|"
    r"zaniechani\w* zwrotu|(?:zwło|opóźni)\w* (?:\w+ )?(?:w|ze) (?:wydani|zwroci|zwrot|opróżnieni|opuszczeni|zdani|przekazani)", re.I)
CHARGE = re.compile(r"\bkar[aąęy]\b|\bkar umown|odszkodowa|zapła|opłat|obciąż|wynagrodzeni|\bpłac|uiszcz|uiści|ponosz|ponies", re.I)
EACH_DAY = re.compile(r"za każd\w+ (?:\w+ )?(?:dzień|dob)|za dzień|za dobę|dziennie", re.I)
# Multiples of the rent that are not a charge: the deposit, a limit, arrears, or a note adding up weekly rent.
DEPOSIT = re.compile(r"kaucj(?!.*(?:\bkar[aąęy]\b|odszkodowa|opłat))", re.I)
NOT_A_CHARGE = re.compile(r"egzekucj|art\. 777|przekr[ao]cz\w*(?: \w+)?\s*$|zaleg\w*[^.;,]{0,40}$", re.I)
LIMIT = re.compile(r"(?:co najmniej|do kwoty|do wysokości)\s*$", re.I)  # but "up to 3 rents" for staying is still a charge
OTHER_PERIOD = re.compile(r"okresow|tygodniow|odset", re.I)

HEADING = re.compile(r"^(\s*§[^\n]{0,60}[^.;,\s])[ \t]*\n(?=\s*(?:\d{1,2}[.)]|[A-ZĄĆĘŁŃÓŚŹŻ]))", re.M)
SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=§|\d{1,2}[.)]\s|[a-z]\)\s|[A-ZĄĆĘŁŃÓŚŹŻ])|\n\s*(?=§|\d{1,2}[.)]\s|[a-z]\)\s|[-•–]\s)")
NUMBERING = re.compile(r"^(?:§\s*\d+\.?\s*|\d{1,2}[.)]\s+|[a-z]\)\s+|[-•–]\s+)+")


def _sentences(text: str) -> list[str]:
    parts = SENTENCE_END.split(HEADING.sub(r"\1.\n", text))
    return [NUMBERING.sub("", " ".join(part.split())) for part in parts]


def _size(match: re.Match, sentence: str) -> tuple[Decimal, bool]:
    """How many monthly rents, and whether that is a daily percentage added up over a month."""
    groups = match.groupdict()
    if groups.get("percent"):
        share = Decimal(groups["percent"].replace(",", ".")) / 100
        if match.re is RENT_PLUS:
            return 1 + share, False
        daily = share < 1 and EACH_DAY.search(sentence) and not re.search("dzienn|dobow", match[0] + sentence[match.end(): match.end() + 2], re.I)
        return (share * 30, True) if daily else (share, False)
    if groups["digits"]:
        return Decimal(groups["digits"]), False
    return Decimal((TIMES | DOUBLE)[(groups["word"] or groups["double"]).lower()]), False


def _charges(sentence: str) -> list[tuple[str, Decimal, bool, re.Match]]:
    found = []
    for pattern in (MULTIPLE, RENT_FIRST, RENT_PLUS):
        for match in pattern.finditer(sentence):
            before = sentence[: match.start()]
            size, daily = _size(match, sentence)
            if size <= 1 or DEPOSIT.search(before) or NOT_A_CHARGE.search(before) or OTHER_PERIOD.search(match[0]):
                continue
            stays = STAYS.search(sentence)
            if stays:
                found.append(("stays", size, daily, match))
            # A daily share or "rent plus 23%" may be interest or VAT, so without "staying" we say nothing.
            elif not daily and pattern is not RENT_PLUS and CHARGE.search(before) and not LIMIT.search(before):
                found.append(("penalty", size, daily, match))
    return found


def _quote(sentence: str, match: re.Match) -> str:
    """The whole sentence, or whole words around the match if the sentence is too long to quote."""
    if len(sentence) <= MAX_QUOTE:
        return sentence
    start, end = max(0, match.start() - 250), min(len(sentence), match.end() + 250)
    start = sentence.index(" ", start) + 1 if start else 0
    end = sentence.rindex(" ", 0, end) if end < len(sentence) else end
    return sentence[start:end]


def check_rent_multiple(text: str, lease: Lease, landlord: Landlord) -> list[Finding]:
    by_kind: dict[str, list] = {"stays": [], "penalty": []}
    for sentence in _sentences(text):
        for kind, size, daily, match in _charges(sentence):
            by_kind[kind].append((size, daily, _quote(sentence, match)))

    def finding(kind: str, rule_id: str, title: str, why: str, sources: tuple, question: str) -> list[Finding]:
        if not by_kind[kind]:
            return []
        size, daily, _ = max(by_kind[kind])
        amount = f"około {multiple(size)} miesięcznego czynszu" if daily else f"{multiple(size)} czynszu"
        quotes = tuple(dict.fromkeys(quote for _, _, quote in by_kind[kind]))
        return [Finding(rule_id, title, Status.CHECK, why.format(amount=amount), sources, quotes, question)]

    uncertain = type_is_uncertain(lease, landlord)
    applies = OVERSTAY_APPLIES.values() if uncertain else [OVERSTAY_APPLIES[lease]] if lease in OVERSTAY_APPLIES else []
    return [
        *finding("stays", "R6", "Opłata za pozostanie w lokalu po zakończeniu najmu",
                 "Za pozostanie w lokalu po zakończeniu najmu umowa przewiduje {amount}. Ustawa mówi o kwocie równej "
                 "czynszowi, jaki właściciel mógłby dostać za ten lokal. Więcej może on żądać, jeśli poniósł większe "
                 "straty. Niektóre sądy uznały podobne zapisy w umowach najmu mieszkań za nieważne.",
                 (OVERSTAY, *applies),
                 "Czy możemy zapisać, że opłata za czas po zakończeniu najmu będzie równa dotychczasowemu czynszowi?"),
        *finding("penalty", "R6-penalty", "Opłata wyższa niż czynsz",
                 "Umowa przewiduje opłatę lub karę w wysokości: {amount}. Karę umowną można zapisać tylko za "
                 "niewykonanie obowiązku innego niż zapłata pieniędzy. Jeśli jest rażąco wygórowana, można żądać jej "
                 "zmniejszenia.",
                 (PENALTY,),
                 "Za co dokładnie naliczana jest ta opłata i skąd wynika jej wysokość? Czy możemy ją obniżyć?"),
    ]
