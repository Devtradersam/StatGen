from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class FlowRule(BaseModel):
    narration: str = Field(min_length=2, max_length=250)
    amount: float = Field(gt=0)
    months: list[int] = Field(min_length=1)
    occurrences_per_month: int = Field(default=1, ge=1, le=31)

    @model_validator(mode="after")
    def validate_schedule(self):
        if any(month < 1 or month > 12 for month in self.months):
            raise ValueError("Choose months from January (1) through December (12).")
        if len(set(self.months)) != len(self.months):
            raise ValueError("Choose each month only once per transaction rule.")
        return self


class PriceRule(BaseModel):
    """A curated price category that should produce recurring statement entries."""

    description: str = Field(min_length=2, max_length=120)
    direction: Literal["inflow", "outflow"]
    appearance: str = Field(default="customer-sales", min_length=2, max_length=60)
    occurrences_per_month: int = Field(default=1, ge=1, le=31)

    @model_validator(mode="after")
    def validate_appearance(self):
        allowed = {
            "inflow": {"customer-sales", "business-sales", "day-to-day-expenses", "personal-expenses"},
            "outflow": {"business-restocking", "business-expenses", "purchase"},
        }
        if self.appearance not in allowed[self.direction]:
            raise ValueError("Choose a transaction type that is available for the selected flow.")
        return self


class MonthlyEndingBalance(BaseModel):
    """A requested closing balance for one calendar month in the statement."""

    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    amount: float = Field(ge=0, multiple_of=0.01)


class StatementRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=200)
    account_number: str = Field(default="4040", min_length=4, max_length=20)
    product: str = Field(default="COOP REGX", min_length=2, max_length=100)
    bank_name: str = Field(default="COOP REGX", max_length=100)
    opening_balance: float = Field(default=0, ge=0)
    start_date: date
    end_date: date
    total_rows: int = Field(default=180, ge=1, le=1000)
    max_date_gap: Literal[4] = 4
    salary_day: int = Field(default=25, ge=1, le=28)
    inflow_count: int = Field(default=0, ge=0, le=1000)
    outflow_count: int = Field(default=0, ge=0, le=1000)
    name_origin: Literal["edo", "yoruba", "igbo", "hausa", "urhobo", "mixed"] = "mixed"
    amount_mode: Literal["round", "any"] = "round"
    salary_enabled: bool = True
    salary_price: float = Field(default=500000, gt=0)
    salary_description: str = Field(default="Salary", min_length=2, max_length=250)
    sms_enabled: bool = True
    stamp_duty_enabled: bool = True
    transfer_charge_enabled: bool = False
    show_inflow_ending_balances: bool = False
    show_outflow_ending_balances: bool = False
    inflow_ending_balance: float | None = Field(default=None, ge=0, multiple_of=0.01)
    outflow_ending_balance: float | None = Field(default=None, ge=0, multiple_of=0.01)
    use_scraped_prices: bool = False
    price_categories: list[str] = Field(default_factory=list)
    price_rules: list[PriceRule] = Field(default_factory=list)
    monthly_ending_balances: list[MonthlyEndingBalance] = Field(default_factory=list)
    inflow_rules: list[FlowRule] = Field(default_factory=lambda: [
        FlowRule(narration="Ft from {name}", amount=10000, months=list(range(1, 13))),
    ])
    outflow_rules: list[FlowRule] = Field(default_factory=lambda: [
        FlowRule(narration="Ft to {name}", amount=5000, months=list(range(1, 13))),
    ])
    seed: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date must be on or after the start date.")
        if self.start_date.day != 1:
            raise ValueError("Start date must be the first day of the month.")
        months = [(target.year, target.month) for target in self.monthly_ending_balances]
        if len(set(months)) != len(months):
            raise ValueError("Choose only one ending balance for each month.")
        for year, month in months:
            if not (self.start_date.year, self.start_date.month) <= (year, month) <= (self.end_date.year, self.end_date.month):
                raise ValueError("Each monthly ending balance must be within the statement dates.")
        price_rule_keys = [(rule.description.strip().lower(), rule.direction) for rule in self.price_rules]
        if len(set(price_rule_keys)) != len(price_rule_keys):
            raise ValueError("Add a price category only once for each flow. Edit its monthly count instead of adding it again.")
        return self


class StatementExportRequest(BaseModel):
    """The exact rows approved in the browser preview."""

    request: StatementRequest
    transactions: list[dict[str, Any]] = Field(min_length=1)
