from sqlalchemy import *

from database.database import Base


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True)
    customer_name = Column(String(200), nullable=False)
    account_number = Column(String(20), unique=True)
    bank_name = Column(String(100))
    branch_code = Column(String(20))
    product = Column(String(100))
    currency = Column(String(10), default="NGN")
    opening_balance = Column(Float)
    current_balance = Column(Float)
    minimum_balance = Column(Float, default=0)
    maximum_balance = Column(Float, default=999999999)
    created_at = Column(DateTime)
    updated_at = Column(DateTime)
