"""Checks the AI's answers against the contract. A fact that fails any check is dropped.

Two checks per fact: the quote must be in the contract, and the number must be in the quote.
Facts without a number (such as "never returned") need a matching word in the quote instead.
"""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from .facts import ContractFacts, ReturnFact

MIN_QUOTE, MAX_QUOTE = 10, 600
AMOUNT = re.compile(r"(?<!\d)(?:\d{1,3}(?:[ .\u00a0\u202f]\d{3})+(?!\d)(?:,\d{1,2}(?!\d))?|\d+(?:[.,]\d{1,2}(?!\d))?)")
OTHER_CURRENCY = re.compile(r"€|\$|£|\b(?:EUR|USD|GBP|CHF|euro)\b", re.I)
MULTIPLES = {
    "jednokrotnoś": 1, "dwukrotnoś": 2, "trzykrotnoś": 3, "czterokrotnoś": 4,
    "pięciokrotnoś": 5, "sześciokrotnoś": 6, "siedmiokrotnoś": 7, "ośmiokrotnoś": 8,
    "dziewięciokrotnoś": 9, "dziesięciokrotnoś": 10, "jedenastokrotnoś": 11, "dwunastokrotnoś": 12,
}

NUMBER_WORDS = {
    "jednego": 1, "jeden": 1, "dwóch": 2, "dwu": 2, "trzech": 3, "czterech": 4, "pięciu": 5, "sześciu": 6,
    "siedmiu": 7, "ośmiu": 8, "dziewięciu": 9, "dziesięciu": 10, "dwunastu": 12, "czternastu": 14,
    "piętnastu": 15, "dwudziestu": 20, "trzydziestu": 30, "czterdziestu": 40, "pięćdziesięciu": 50,
    "sześćdziesięciu": 60, "dziewięćdziesięciu": 90, "półtora": Decimal("1.5"),
    # The same numbers in their basic forms, as in "sześć tygodni po opuszczeniu lokalu".
    "dwa": 2, "dwie": 2, "trzy": 3, "cztery": 4, "pięć": 5, "sześć": 6, "siedem": 7, "osiem": 8, "dziewięć": 9,
    "dziesięć": 10, "dwanaście": 12, "czternaście": 14, "piętnaście": 15, "dwadzieścia": 20, "trzydzieści": 30,
    "czterdzieści": 40, "pięćdziesiąt": 50, "sześćdziesiąt": 60, "dziewięćdziesiąt": 90,
}
_WORD = rf"(?:{'|'.join(NUMBER_WORDS)})"
DEADLINE = re.compile(
    rf"(?:(?<![\d.,])(?P<digits>\d{{1,3}}(?:,\d)?)(?:-(?:tu|stu|go|ego|ch|ech|u|ciu|miu))?|\b(?P<words>{_WORD}(?:\s+{_WORD})?))"
    r"(?:\s*\([^)]*\))?[\s-]*"
    r"(?:(?P<working>dni\s+robocz)|(?P<days>dni\b|dniow)|(?P<weeks>tygodni|tygodnie|tydzień)|(?P<months>miesi(?:ąca|ąc|ęcy|ące)\b))")
# "w ciągu miesiąca" means one month without saying "one".
ONE = re.compile(r"\b(?:w ciągu|w terminie|do|przez|po upływie)\s+(?:(?P<months>miesiąca\b)|(?P<weeks>tygodnia\b))|"
                 r"\b(?P<monthly>terminie miesięcznym|miesięcznym terminie|miesiąc(?=,? (?:licząc )?od\b))")
# "równa dwóm miesięcznym czynszom" is a multiple too.
RENTS = re.compile(rf"(?:(?<![\d.,])(?<!\d )(?P<digits>\d{{1,2}})|\b(?P<word>{_WORD}|dwóm|trzem|czterem))"
                   r"\s+(?:miesięczn\w+\s+)?czynsz(?:e|y|ów|om)\b")

NAMES_DEPOSIT = re.compile(r"kaucj|depozyt|zabezpiecz", re.I)
NAMES_VACATING = re.compile(
    r"opróżni|opuszcz|wyprowadz|zwolnieni|wydani|zdani|przekazani|zwrot\w* (?:przedmiotu|lokal|mieszkani)", re.I)
NO_DEPOSIT = re.compile(r"nie (?:jest |będzie )?(?:pobiera\w*|wymaga\w*)(?: się)? kaucji|kaucj\w+ nie (?:jest |będzie )?"
                        r"(?:się )?(?:pobiera|wymaga)\w*|\bbez (?:pobierania )?kaucji", re.I)
NEVER_RETURNED = re.compile(r"bezzwrotn|nie (?:podlega|będzie podlegał?a?) zwrotowi|nie (?:zostanie|będzie|jest) zwr[aó]c", re.I)
CONDITION = re.compile(r"\b(?:w przypadku|w razie|jeżeli|jeśli|gdy|chyba|o ile|do czasu|przed)\b", re.I)
NAMES_INDEXATION = re.compile(r"walory|indeks|nominaln|tej samej (?:wysokości|kwocie)|niezmienion", re.I)
NAMES_DEDUCTION = re.compile(r"potrąc|pomniejsz|odlicz|odj[ęą]|zaspok|pokry|rozlicz\w* z\b|\bz (?:kwoty |wpłaconej )?kaucji|"
                             r"kaucj\w+ zabezpiecz", re.I)
# Costs charged whatever the tenant did. Paying for damage depends on damage; these do not.
ALWAYS_CHARGED = re.compile(r"niezależnie od|bez względu na|każdorazowo|po każdym|obowiązkow", re.I)
RETURN_CLAUSE = re.compile(r"kaucj[^§]{0,200}?zwr[aoó]|zwr[aoó]\w*\s+(?:\w+\s+)?kaucj", re.I)


@dataclass(frozen=True)
class VerifiedReturn:
    # "failed" means the AI's answer did not check out, so we know nothing.
    state: Literal["ok", "not_found", "failed"] = "failed"
    refund: Literal["yes", "never", "sometimes"] = "yes"
    deadline: tuple[Decimal, str] | None = None
    several_deadlines: bool = False
    starts_from: str = "not_stated"
    quote: str | None = None


@dataclass(frozen=True)
class VerifiedClause:
    """A clause that is either worth a look or not. Nothing to report by default."""

    state: Literal["ok", "not_found", "failed"] = "not_found"
    worth_checking: bool = False
    quote: str | None = None


@dataclass(frozen=True)
class VerifiedFacts:
    deposit: Decimal | None = None
    deposit_months: Decimal | None = None
    rent: Decimal | None = None
    rent_is_combined: bool = False  # rent and other charges given as one sum
    deposit_quote: str | None = None
    rent_quote: str | None = None
    names_deposit: bool = False  # the contract mentions a deposit at all
    deposit_return: VerifiedReturn = VerifiedReturn()
    deductions: VerifiedClause = VerifiedClause()
    indexation: VerifiedClause = VerifiedClause()


def _squash(text: str) -> str:
    return " ".join(text.split())


def quote_in_contract(quote: str | None, contract: str) -> bool:
    """Exact match, ignoring only whitespace. A quote may not start or end inside a number."""
    quote, contract = _squash(quote or ""), _squash(contract)
    if not MIN_QUOTE <= len(quote) <= MAX_QUOTE:
        return False
    for match in re.finditer(re.escape(quote), contract):
        before, after = contract[: match.start()], contract[match.end():]
        cut_start = quote[0].isdigit() and (
            before[-1:].isdigit() or (re.match(r"\d{3}(?!\d)", quote) and re.search(r"\d[ .]$", before[-2:])))
        cut_end = quote[-1].isdigit() and re.match(r"\d|[ .]\d{3}(?!\d)|,\d", after)
        if not cut_start and not cut_end:
            return True
    return False


def amounts_in(text: str) -> set[Decimal]:
    """Every number in the text, read the Polish way: "2 500,00" and "2.500,00" are 2500."""
    found = set()
    for token in AMOUNT.findall(text):
        whole, _, cents = re.sub(r"[.,](\d{1,2})$", r"|\1", token).partition("|")
        found.add(Decimal(re.sub(r"\D", "", whole) + "." + (cents or "0")))
    return found


def _multiples_in(text: str) -> set[Decimal]:
    found = {Decimal(n) for n in re.findall(r"\b(\d{1,2})\s?-?\s?krotnoś", text)}
    for match in RENTS.finditer(_squash(text).lower()):
        found.add(Decimal(match["digits"] or (NUMBER_WORDS | {"dwóm": 2, "trzem": 3, "czterem": 4})[match["word"]]))
    return found | {Decimal(n) for stem, n in MULTIPLES.items() if re.search(rf"\b{stem}", text.lower())}


def deadlines_in(text: str) -> set[tuple[Decimal, str]]:
    """Every deadline in the text: "w terminie 14 dni" is (14, "days")."""
    text, found = _squash(text).lower(), set()
    for match in DEADLINE.finditer(text):
        if match["digits"]:
            number = Decimal(match["digits"].replace(",", "."))
        else:
            number = sum((Decimal(NUMBER_WORDS[word]) for word in match["words"].split()), Decimal(0))
        unit = next(u for u in ("working", "days", "weeks", "months") if match[u])
        found.add((number, "working_days" if unit == "working" else unit))
    for match in ONE.finditer(text):
        found.add((Decimal(1), "weeks" if match["weeks"] else "months"))
    return found


def _verify_return(fact: ReturnFact, contract: str) -> VerifiedReturn:
    if fact.status == "not_found":
        # "Missing" is a claim too. If the text visibly talks about returning the deposit, don't make it.
        return VerifiedReturn("failed" if RETURN_CLAUSE.search(_squash(contract)) else "not_found")
    if fact.status != "stated" or fact.refund == "unclear" or not quote_in_contract(fact.quote, contract) \
            or not NAMES_DEPOSIT.search(fact.quote):
        return VerifiedReturn()
    quote, in_quote = _squash(fact.quote), deadlines_in(fact.quote)
    deadline = None
    if fact.deadline_number is not None and fact.deadline_unit is not None:
        deadline = (Decimal(str(fact.deadline_number)), fact.deadline_unit)
    if deadline not in in_quote and (deadline or in_quote):  # wrong deadline, or one the AI left out
        return VerifiedReturn()
    if deadline and fact.starts_from == "vacating" and not NAMES_VACATING.search(quote):
        return VerifiedReturn()
    refund = fact.refund
    if refund == "never" and (not NEVER_RETURNED.search(quote) or CONDITION.search(quote)):
        refund = "sometimes"  # the words don't prove "never", so only suggest checking
    return VerifiedReturn("ok", refund, deadline, len(in_quote) > 1, fact.starts_from, quote)


def _verify_clause(stated: bool, worth_checking: bool, quote: str | None, contract: str,
                   must_mention: re.Pattern | None = None) -> VerifiedClause:
    if not stated:
        return VerifiedClause()
    if not quote_in_contract(quote, contract) or (must_mention and not must_mention.search(quote)):
        return VerifiedClause("failed")
    return VerifiedClause("ok", worth_checking, _squash(quote))


def _keep(value: float | None, allowed: set[Decimal]) -> Decimal | None:
    if value is None:
        return None
    value = Decimal(str(value))
    return value if value in allowed else None


def verify(facts: ContractFacts, contract: str) -> VerifiedFacts:
    dep, rent = facts.deposit, facts.rent
    ded, idx = facts.deductions, facts.indexation
    out = {
        "names_deposit": bool(NAMES_DEPOSIT.search(NO_DEPOSIT.sub("", _squash(contract)))),
        "deposit_return": _verify_return(facts.deposit_return, contract),
        # The quote must be about deductions, not just be real. The AI's "ordinary" is overruled by clear wording.
        "deductions": _verify_clause(
            ded.status == "stated" and bool(NAMES_DEDUCTION.search(_squash(contract))),
            ded.scope != "owed_by_tenant" or bool(ALWAYS_CHARGED.search(ded.quote or "")),
            ded.quote, contract, NAMES_DEDUCTION),
        # Only a claim that indexation is excluded matters, and only if the contract mentions it anywhere.
        "indexation": _verify_clause(idx.status == "stated" and idx.excluded is not False
                                     and bool(NAMES_INDEXATION.search(_squash(contract))), True, idx.quote, contract,
                                     NAMES_INDEXATION),
    }
    if dep.status == "stated" and quote_in_contract(dep.quote, contract) and not OTHER_CURRENCY.search(dep.quote):
        amount, claimed, written = _keep(dep.amount_pln, amounts_in(dep.quote)), dep.months_of_rent, _multiples_in(dep.quote)
        if amount is not None and not written:
            claimed = None  # the AI worked the multiple out itself; the amount is proven, so ignore the extra
        months = _keep(claimed, written)
        # One wrong number makes the whole fact untrustworthy, so both must hold.
        if (amount is not None) == (dep.amount_pln is not None) and (months is not None) == (claimed is not None) \
                and (amount is not None or months is not None):
            out |= {"deposit": amount, "deposit_months": months, "deposit_quote": _squash(dep.quote)}
    if rent.status == "stated" and quote_in_contract(rent.quote, contract) and not OTHER_CURRENCY.search(rent.quote):
        amount = _keep(rent.amount_pln, amounts_in(rent.quote))
        if amount is not None:
            out |= {"rent": amount, "rent_quote": _squash(rent.quote),
                    "rent_is_combined": rent.includes_other_charges != "no"}
    return VerifiedFacts(**out)
