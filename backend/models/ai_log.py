from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String

from database.database import Base


class AILog(Base):
    __tablename__ = "ai_logs"

    id = Column(Integer, primary_key=True)
    provider = Column(String(50))
    prompt = Column(String)
    response = Column(String)
    created_at = Column(String)
