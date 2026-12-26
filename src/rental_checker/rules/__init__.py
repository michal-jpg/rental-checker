"""All legal rules. Each one is ordinary code that turns verified facts, or the contract text itself, into findings."""

from ..model import Finding, Landlord, Lease, Status
from ..verify import VerifiedFacts
from .deposit import check_deposit
from .deposit_return import check_deposit_return
from .essentials import check_essentials
from .rent_increase import check_rent_increase
from .rent_multiple import check_rent_multiple
from .termination import check_termination

ORDER = [Status.CONFLICT, Status.MISSING, Status.CHECK, Status.UNKNOWN, Status.PRACTICE, Status.NO_PROBLEM]


def check_all(facts: VerifiedFacts, text: str, lease: Lease, landlord: Landlord) -> list[Finding]:
    """Every finding, most serious first."""
    found = [check_deposit(facts, lease, landlord), *check_deposit_return(facts, lease, landlord),
             *check_rent_increase(text, lease, landlord), *check_termination(text, lease, landlord),
             *check_rent_multiple(text, lease, landlord), *check_essentials(text, lease, landlord)]
    return sorted(found, key=lambda finding: ORDER.index(finding.status))
