"""Rule R1: is the deposit above the legal limit? See RULES.md.

Limits: 12x monthly rent for a standard lease, 6x for okazjonalny and instytucjonalny.
"""

from decimal import Decimal

from ..model import Finding, Landlord, Lease, Status
from ..verify import VerifiedFacts
from .common import source, type_is_uncertain

TITLE = "Wysokość kaucji"


SOURCES = {
    Lease.STANDARD: source("art. 6 ust. 1", 4, "najem zwykły"),
    Lease.OKAZJONALNY: source("art. 19a ust. 4", 12, "najem okazjonalny"),
    Lease.INSTYTUCJONALNY: source("art. 19f ust. 5", 13, "najem instytucjonalny"),
}
LIMITS = {Lease.STANDARD: 12, Lease.OKAZJONALNY: 6, Lease.INSTYTUCJONALNY: 6}


def _zl(amount: Decimal) -> str:
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",") + " zł"


def _multiple(n: Decimal) -> str:
    """8 -> "8-krotność". Says "ponad"/"prawie" when rounding would hide which side of a limit we are on."""
    rounded = n.quantize(Decimal("0.01"))
    prefix = "ponad " if rounded < n else "prawie " if rounded > n else ""
    return f"{prefix}{rounded.normalize():f}-krotność".replace(".", ",")


def check_deposit(facts: VerifiedFacts, lease: Lease, landlord: Landlord) -> Finding:
    uncertain = type_is_uncertain(lease, landlord)
    mismatch = uncertain and lease is not Lease.UNSURE
    sources = tuple(SOURCES.values()) if uncertain else (SOURCES[lease],)
    limits = {12, 6} if uncertain else {LIMITS[lease]}

    def finding(status: Status, explanation: str, question: str | None = None) -> Finding:
        quotes = tuple(q for q in (facts.deposit_quote, facts.rent_quote) if q)
        return Finding("R1", TITLE, status, explanation, sources, quotes, question)

    def unknown(why: str) -> Finding:
        return finding(Status.UNKNOWN, why, "Czy mogą Państwo potwierdzić wysokość kaucji oraz wysokość samego "
                       "miesięcznego czynszu, bez opłat za media i innych opłat?")

    # Work out deposit (left) and one month's rent (right), then compare left with limit x right.
    # Multiplying avoids the rounding errors that dividing would cause at the exact limit.
    if facts.deposit is not None:
        if facts.rent is None or facts.rent <= 0:
            return unknown("Znaleźliśmy kwotę kaucji, ale nie udało się potwierdzić wysokości czynszu, "
                           "więc nie możemy porównać ich z limitem.")
        if facts.rent_is_combined:
            return unknown("Umowa podaje czynsz razem z innymi opłatami lub nie rozdziela ich jasno. "
                           "Limit kaucji liczy się od samego czynszu.")
        deposit, month = facts.deposit, facts.rent
        if facts.deposit_months is not None and deposit != facts.deposit_months * month:
            return unknown("Kwota kaucji nie zgadza się z podaną krotnością czynszu.")
        what = f"Kaucja ({_zl(deposit)}) to {_multiple(deposit / month)} miesięcznego czynszu ({_zl(month)})."
    elif facts.deposit_months is not None:
        deposit, month = facts.deposit_months, Decimal(1)
        what = f"Kaucja to {_multiple(deposit)} miesięcznego czynszu."
    else:
        return unknown("Nie udało się potwierdzić wysokości kaucji w tekście umowy.")

    exceeded = {limit for limit in limits if deposit > limit * month}
    note = " Rodzaj umowy nie pasuje do wskazanego wynajmującego, więc nie wiemy, który limit obowiązuje." if mismatch else ""
    if not exceeded:
        return finding(Status.NO_PROBLEM, f"{what} Nie przekracza to limitu {min(limits)}× czynszu.{note}")
    if exceeded == limits:
        limit = max(limits)
        return finding(
            Status.CONFLICT,
            f"{what} Ustawowy limit to {limit}× czynszu, czyli {_zl(limit * month)}.{note}"
            if facts.deposit is not None else f"{what} Ustawowy limit to {limit}-krotność.{note}",
            f"Kaucja w umowie przekracza {limit}-krotność miesięcznego czynszu. Zgodnie z "
            f"{sources[0].article} ustawy o ochronie praw lokatorów to górny limit. "
            "Czy możemy obniżyć kaucję do tej wysokości?")
    return finding(
        Status.CHECK,
        f"{what} To mieści się w limicie najmu zwykłego (12×), ale przekracza limit najmu "
        f"okazjonalnego i instytucjonalnego (6×).{note}",
        "Czy mogą Państwo potwierdzić, jaki to rodzaj najmu: zwykły, okazjonalny czy instytucjonalny? "
        "Od tego zależy maksymalna wysokość kaucji.")
