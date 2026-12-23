import json
from pathlib import Path

import pytest

from rental_checker.facts import (
    ContractFacts, DeductionsFact, DepositFact, IndexationFact, RentFact, ReturnFact)

SYNTHETIC = Path(__file__).parent.parent / "contracts/synthetic"


@pytest.fixture
def sample_pdf() -> bytes:
    return (SYNTHETIC / "okazjonalny-kaucja-8x.pdf").read_bytes()


@pytest.fixture
def expected() -> dict:
    return json.loads((SYNTHETIC / "okazjonalny-kaucja-8x.expected.json").read_text())


def make_facts(deposit=None, rent=None, *, months=None, deposit_quote=None, rent_quote=None,
               deposit_status="stated", rent_status="stated", other_charges="no",
               returned=None, deductions=None, indexation=None) -> ContractFacts:
    """What an AI reply looks like. Quotes default to None."""
    return ContractFacts(
        deposit=DepositFact(status=deposit_status, amount_pln=deposit, months_of_rent=months,
                            quote=deposit_quote),
        rent=RentFact(status=rent_status, amount_pln=rent, includes_other_charges=other_charges,
                      quote=rent_quote),
        deposit_return=returned or make_return(status="not_found"),
        deductions=deductions or DeductionsFact(status="not_found", scope=None, quote=None),
        indexation=indexation or IndexationFact(status="not_found", excluded=None, quote=None),
    )


def make_return(number=None, unit=None, starts_from="vacating", quote=None, *, status="stated", refund="yes"):
    return ReturnFact(status=status, refund=refund, deadline_number=number, deadline_unit=unit,
                      starts_from=starts_from, quote=quote)


class FakeExtractor:
    """Stands in for Claude: returns fixed facts and remembers what it was sent."""

    kind = "claude"
    model = "fake"

    def __init__(self, facts: ContractFacts):
        self.facts = facts
        self.received: list[str] = []

    def extract(self, text: str) -> ContractFacts:
        self.received.append(text)
        return self.facts
