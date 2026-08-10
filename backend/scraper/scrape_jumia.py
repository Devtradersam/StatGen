"""Jumia Nigeria product scraper."""

import logging
import random
import time
from typing import Any
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

try:
    from .prices import CATEGORY_TERMS, first_text, infer_unit, parse_price
except ImportError:
    from prices import CATEGORY_TERMS, first_text, infer_unit, parse_price

LOGGER = logging.getLogger(__name__)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def scrape_jumia(custom_terms: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
    """Fetch up to ten products per configured Jumia search term."""
    results: list[dict[str, Any]] = []
    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        for category, terms in {**CATEGORY_TERMS, **(custom_terms or {})}.items():
            for term in terms:
                try:
                    response = client.get(f"https://www.jumia.com.ng/catalog/?q={quote_plus(term)}")
                    response.raise_for_status()
                    cards = BeautifulSoup(response.text, "lxml").select("article.prd, .prd")[:10]
                    for card in cards:
                        title = first_text(card, ("h3.name", ".name", "h3"))
                        price = parse_price(first_text(card, ("div.prc", ".prc", "[class*=price]")))
                        if title and price:
                            brand = first_text(card, (".bdg", ".brand", "[class*=brand]"), title.split()[0])
                            results.append(_product(category, title, brand, price))
                except (httpx.HTTPError, ValueError) as error:
                    LOGGER.warning("Jumia search failed for %s: %s", term, error)
                time.sleep(random.uniform(1, 3))
    return results


def _product(category: str, title: str, business: str, price: tuple[float, float]) -> dict[str, Any]:
    return {"category": category, "product_name": title, "business_name": business, "location": "Lagos", "unit": infer_unit(title), "min_price": price[0], "max_price": price[1], "source": "jumia"}
