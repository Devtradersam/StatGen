from sqlalchemy import *

from database.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer)
    profile_id = Column(Integer)
    event_id = Column(Integer)
    bank_id = Column(Integer)
    merchant_id = Column(Integer)
    transaction_date = Column(String(30))
    posting_date = Column(String(30))
    transaction_time = Column(String(20))
    narration = Column(String(500))
    reference = Column(String(150))
    previous_reference = Column(String(150))
    debit = Column(Float)
    credit = Column(Float)
    running_balance = Column(Float)
    branch = Column(String(50))
    product = Column(String(100))
    ledger = Column(String(100))
    maker = Column(String(100))
    checker = Column(String(100))
    batch_number = Column(String(100))
    level = Column(String(20))
    category = Column(String(80))
    channel = Column(String(80))
    status = Column(String(20))
    remarks = Column(String)
    generated = Column(Boolean)
    created_at = Column(DateTime)
