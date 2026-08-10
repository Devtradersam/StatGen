from sqlalchemy import Boolean, Column, Float, Integer, String

from database.database import Base


class Rule(Base):
    __tablename__ = "rules"

    id = Column(Integer, primary_key=True)
    direction = Column(String(20))
    narration = Column(String(300))
    minimum = Column(Float)
    maximum = Column(Float)
    category = Column(String(80))
    enabled = Column(Boolean, default=True)
