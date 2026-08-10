from sqlalchemy import *

from database.database import Base


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    event_name = Column(String(100))
    category = Column(String(80))
    narration = Column(String(300))
    channel = Column(String(50))
    minimum = Column(Float)
    maximum = Column(Float)
    probability = Column(Integer)
    creates_sms = Column(Boolean)
    creates_stamp = Column(Boolean)
    creates_transfer_charge = Column(Boolean)
    creates_maintenance = Column(Boolean)
    creates_vat = Column(Boolean)
    enabled = Column(Boolean, default=True)
