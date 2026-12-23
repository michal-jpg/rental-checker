"""Shared by all rules: links to the act, and when the lease type can't be relied on."""

from ..model import Landlord, Lease, LegalSource

ACT = "Ustawa o ochronie praw lokatorów (t.j. Dz.U. 2023 poz. 725)"
PDF = "https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf"


def source(article: str, page: int, applies_to: str) -> LegalSource:
    return LegalSource(article, ACT, f"{PDF}#page={page}", applies_to, checked_on="2026-12-23")


def type_is_uncertain(lease: Lease, landlord: Landlord) -> bool:
    """True if the user isn't sure, or the landlord doesn't fit the chosen type.

    okazjonalny requires a landlord without a rental business; instytucjonalny requires one with it.
    """
    return lease is Lease.UNSURE or (lease, landlord) in {
        (Lease.OKAZJONALNY, Landlord.BUSINESS), (Lease.INSTYTUCJONALNY, Landlord.NOT_BUSINESS)}
