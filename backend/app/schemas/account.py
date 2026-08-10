from typing import Optional

from pydantic import BaseModel


class AccountBase(BaseModel):
    account_name: str
    account_number: str
    bank_name: str
    opening_balance: float
    tribe: str = "mixed"


class AccountCreate(AccountBase):
    pass


class AccountUpdate(BaseModel):
    account_name: Optional[str] = None
    bank_name: Optional[str] = None
    opening_balance: Optional[float] = None
    tribe: Optional[str] = None


class AccountResponse(AccountBase):
    id: int

    class Config:
        from_attributes = True
