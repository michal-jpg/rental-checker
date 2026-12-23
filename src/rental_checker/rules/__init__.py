"""All legal rules. Each one is ordinary code that turns verified facts into findings."""

from ..model import Finding, Landlord, Lease, Status
from ..verify import VerifiedFacts
from .deposit import check_deposit
from .deposit_return import check_deposit_return

ORDER = [Status.CONFLICT, Status.MISSING, Status.CHECK, Status.UNKNOWN, Status.NO_PROBLEM]


def check_all(facts: VerifiedFacts, lease: Lease, landlord: Landlord) -> list[Finding]:
    """Every finding, most serious first."""
    found = [check_deposit(facts, lease, landlord), *check_deposit_return(facts, lease, landlord)]
    return sorted(found, key=lambda finding: ORDER.index(finding.status))
