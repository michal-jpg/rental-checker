"""Shared by all rules: links to the acts, multiples of the rent, and when the lease type can't be relied on."""

from decimal import Decimal

from ..model import Landlord, Lease, LegalSource

ACT = "Ustawa o ochronie praw lokatorów (t.j. Dz.U. 2023 poz. 725)"
PDF = "https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf"
KC = "Kodeks cywilny (t.j. Dz.U. 2026 poz. 795)"
KC_PDF = "https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf"


def source(article: str, page: int, applies_to: str, checked_on: str = "2026-12-23",
           act: str = ACT, pdf: str = PDF) -> LegalSource:
    return LegalSource(article, act, f"{pdf}#page={page}", applies_to, checked_on)


def multiple(n: Decimal) -> str:
    """8 -> "8-krotność". Says "ponad"/"prawie" when rounding would hide which side of a limit we are on."""
    rounded = n.quantize(Decimal("0.01"))
    prefix = "ponad " if rounded < n else "prawie " if rounded > n else ""
    return f"{prefix}{rounded.normalize():f}-krotność".replace(".", ",")


def type_is_uncertain(lease: Lease, landlord: Landlord) -> bool:
    """True if the user isn't sure, or the landlord doesn't fit the chosen type.

    okazjonalny requires a landlord without a rental business; instytucjonalny requires one with it.
    """
    return lease is Lease.UNSURE or (lease, landlord) in {
        (Lease.OKAZJONALNY, Landlord.BUSINESS), (Lease.INSTYTUCJONALNY, Landlord.NOT_BUSINESS)}
