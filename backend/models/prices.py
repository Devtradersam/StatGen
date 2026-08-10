from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from database.database import Base


class ScrapedProduct(Base):
    """A product and price range collected from a supported marketplace."""

    __tablename__ = "scraped_products"

    id = Column(Integer, primary_key=True)
    category = Column(String(80), nullable=False, index=True)
    product_name = Column(String(300), nullable=False)
    business_name = Column(String(200), nullable=False)
    location = Column(String(150), nullable=False)
    unit = Column(String(80), nullable=False)
    min_price = Column(Float, nullable=False)
    max_price = Column(Float, nullable=False)
    source = Column(String(50), nullable=False)
    scraped_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
