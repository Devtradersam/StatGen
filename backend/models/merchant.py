from sqlalchemy import *

from database.database import Base


class Merchant(Base):
    __tablename__ = "merchants"

    id = Column(Integer, primary_key=True)
    merchant_name = Column(String(150))
    category = Column(String(100))
    channel = Column(String(50))
    minimum = Column(Float)
    maximum = Column(Float)
    enabled = Column(Boolean, default=True)
