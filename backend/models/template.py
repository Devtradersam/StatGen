from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String

from database.database import Base


class Template(Base):
    __tablename__ = "templates"

    id = Column(Integer, primary_key=True)
    template_name = Column(String(100))
    json_data = Column(String)
    created_at = Column(String)
