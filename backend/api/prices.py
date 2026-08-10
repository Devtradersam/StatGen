"""Endpoints for refreshing and inspecting local marketplace prices."""

from collections import Counter

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from models.prices import ScrapedProduct
from scraper.run_all import run_all_scrapers

router = APIRouter(prefix="/api/prices", tags=["Prices"])


class PriceRefreshRequest(BaseModel):
    search_terms: list[str] = Field(default_factory=list, max_length=12)


@router.post("/refresh")
def refresh_prices(background_tasks: BackgroundTasks, payload: PriceRefreshRequest | None = None):
    """Start a polite marketplace refresh without blocking the HTTP request."""
    background_tasks.add_task(run_all_scrapers, payload.search_terms if payload else [])
    return {"status": "scraping_started", "message": "Scraping in background..."}


@router.get("/status")
def price_status(db: Session = Depends(get_db)):
    """Return saved-product counts and the newest successful scrape time."""
    rows = db.query(ScrapedProduct.category, func.count(ScrapedProduct.id)).group_by(ScrapedProduct.category).all()
    return {"total": sum(count for _, count in rows), "by_category": dict(rows), "last_scraped": db.query(func.max(ScrapedProduct.scraped_at)).scalar()}


@router.get("/products")
def products(category: str, limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    """List recently scraped products in one category."""
    records = db.query(ScrapedProduct).filter(ScrapedProduct.category == category).order_by(ScrapedProduct.scraped_at.desc()).limit(limit).all()
    return [{"category": item.category, "product_name": item.product_name, "business_name": item.business_name, "location": item.location, "unit": item.unit, "min_price": item.min_price, "max_price": item.max_price, "source": item.source, "scraped_at": item.scraped_at} for item in records]
