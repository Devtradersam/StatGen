"""Run all marketplace scrapers and persist their results."""

from collections import Counter
from datetime import datetime
from typing import Any

from database.database import SessionLocal
from models.prices import ScrapedProduct

def run_all_scrapers(search_terms: list[str] | None = None) -> dict[str, Any]:
    """Collect, deduplicate, and save all marketplace prices."""
    # Scraper libraries are optional at application startup.  Importing them
    # here keeps statement generation available until a price refresh is run.
    if __package__:
        from .scrape_jiji import scrape_jiji
        from .scrape_jumia import scrape_jumia
        from .scrape_pricepally import scrape_pricepally
    else:  # Supports: python scraper/run_all.py
        from scrape_jiji import scrape_jiji
        from scrape_jumia import scrape_jumia
        from scrape_pricepally import scrape_pricepally

    if __package__:
        from .prices import custom_category
    else:  # Supports: python scraper/run_all.py
        from prices import custom_category

    custom_terms = {
        custom_category(term): [term.strip()]
        for term in (search_terms or [])
        if term and term.strip()
    }
    products: list[dict[str, Any]] = []
    for scraper in (scrape_jumia, scrape_jiji, scrape_pricepally):
        for product in scraper(custom_terms):
            product["scraped_at"] = datetime.utcnow()
            products.append(product)
    deduplicated: dict[tuple[str, str], dict[str, Any]] = {}
    for product in products:
        key = (product["category"], product["product_name"].strip().lower())
        if key not in deduplicated or product["scraped_at"] > deduplicated[key]["scraped_at"]:
            deduplicated[key] = product
    db = SessionLocal()
    try:
        for product in deduplicated.values():
            existing = db.query(ScrapedProduct).filter(ScrapedProduct.category == product["category"], ScrapedProduct.product_name == product["product_name"]).first()
            if existing:
                for key, value in product.items():
                    setattr(existing, key, value)
            else:
                db.add(ScrapedProduct(**product))
        db.commit()
        counts = Counter(product["category"] for product in deduplicated.values())
        result = {"total_saved": len(deduplicated), "by_category": dict(counts)}
        print(f"Saved {result['total_saved']} products: {result['by_category']}")
        return result
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_all_scrapers()
