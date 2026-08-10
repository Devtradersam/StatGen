from pydantic import BaseModel


class TransactionCreate(BaseModel):
    transaction_date: str
    narration: str
    reference: str
    debit: float
    credit: float
    balance: float
    transaction_type: str


class TransactionResponse(TransactionCreate):
    id: int
    account_id: int

    class Config:
        from_attributes = True
