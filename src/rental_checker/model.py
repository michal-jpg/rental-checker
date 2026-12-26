"""The words the rest of the app shares: lease types, statuses, sources and findings."""

from dataclasses import dataclass
from enum import StrEnum


class Lease(StrEnum):
    STANDARD = "standard"
    OKAZJONALNY = "okazjonalny"
    INSTYTUCJONALNY = "instytucjonalny"
    UNSURE = "unsure"


class Landlord(StrEnum):
    """The law asks whether the landlord runs a rental business, not "private or company"."""

    NOT_BUSINESS = "not_business"
    BUSINESS = "business"
    UNSURE = "unsure"


class Status(StrEnum):
    CONFLICT = "conflict"      # breaks a clear rule; only code may say this
    CHECK = "check"            # unclear or depends on something we don't know
    MISSING = "missing"        # something important is not in the contract
    PRACTICE = "practice"      # good advice the law doesn't ask for, so it has no legal source
    UNKNOWN = "unknown"        # a fact is missing or could not be verified
    NO_PROBLEM = "no_problem"  # this one rule found nothing; never means "safe"


@dataclass(frozen=True)
class LegalSource:
    article: str
    act: str
    url: str
    applies_to: str
    checked_on: str
    review_status: str = "not reviewed by a lawyer"


@dataclass(frozen=True)
class Finding:
    rule_id: str
    title: str
    status: Status
    explanation: str
    sources: tuple[LegalSource, ...]
    quotes: tuple[str, ...] = ()
    question: str | None = None
