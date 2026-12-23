"""What the AI is allowed to return: facts and quotes. There is no field for a legal opinion."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

FactStatus = Literal["stated", "not_found", "unclear"]


class DepositFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: FactStatus
    amount_pln: float | None
    months_of_rent: float | None
    quote: str | None


class RentFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: FactStatus
    amount_pln: float | None
    includes_other_charges: Literal["yes", "no", "unclear"]
    quote: str | None


class ReturnFact(BaseModel):
    """What the contract says about giving the deposit back."""

    model_config = ConfigDict(extra="forbid")
    status: FactStatus
    refund: Literal["yes", "never", "sometimes", "unclear"]
    deadline_number: float | None
    deadline_unit: Literal["days", "working_days", "weeks", "months"] | None
    starts_from: Literal["vacating", "contract_end", "other", "not_stated"]
    quote: str | None


class DeductionsFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["stated", "not_found"]
    scope: Literal["owed_by_tenant", "other_or_vague"] | None
    quote: str | None


class IndexationFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["stated", "not_found"]
    excluded: bool | None
    quote: str | None


class ContractFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deposit: DepositFact
    rent: RentFact
    deposit_return: ReturnFact
    deductions: DeductionsFact
    indexation: IndexationFact
