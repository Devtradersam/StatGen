from sqlalchemy import *

from database.database import Base


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True)
    profile_name = Column(String(100))
    account_type = Column(String(50))
    business_type = Column(String(100))
    minimum_balance = Column(Float)
    maximum_balance = Column(Float)
    total_transactions = Column(Integer)
    inflow_count = Column(Integer)
    outflow_count = Column(Integer)
    inflow_probability = Column(Integer)
    salary_enabled = Column(Boolean)
    transfer_enabled = Column(Boolean)
    sms_enabled = Column(Boolean)
    stamp_enabled = Column(Boolean)
    atm_enabled = Column(Boolean)
    pos_enabled = Column(Boolean)
    utility_enabled = Column(Boolean)
    maintenance_enabled = Column(Boolean)
    card_enabled = Column(Boolean)
    ai_enabled = Column(Boolean)
    active = Column(Boolean, default=True)
