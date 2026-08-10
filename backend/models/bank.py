from sqlalchemy import *

from database.database import Base


class Bank(Base):
    __tablename__ = "banks"

    id = Column(Integer, primary_key=True)
    bank_name = Column(String(100), unique=True)
    bank_code = Column(String(20))
    statement_type = Column(String(50))
    currency = Column(String(10), default="NGN")
    branch_prefix = Column(String(20))
    sms_charge = Column(Float, default=5)
    stamp_duty = Column(Float, default=50)
    transfer_charge = Column(Float, default=10)
    maintenance_charge = Column(Float, default=0)
    enabled = Column(Boolean, default=True)
