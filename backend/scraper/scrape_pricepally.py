"""Pricepally food and catering product scraper."""

import logging
import random
import time
from typing import Any
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup

try:
    from .prices import PRICEPALLY_TERMS, first_text, infer_unit, parse_price
except ImportError:
    from prices import PRICEPALLY_TERMS, first_text, infer_unit, parse_price

LOGGER = logging.getLogger(__name__)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def scrape_pricepally(custom_terms: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
    """Fetch food and catering products from Pricepally search pages."""
    results: list[dict[str, Any]] = []
    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        # Pricepally is food-focused, but a custom search may still return a
        # useful result, so include it in the same refresh.
        for category, terms in {**PRICEPALLY_TERMS, **(custom_terms or {})}.items():
            for term in terms:
                try:
                    response = client.get(f"https://pricepally.com/products?search={quote_plus(term)}")
                    response.raise_for_status()
                    cards = BeautifulSoup(response.text, "lxml").select("article, [class*=product], [class*=Product]")[:10]
                    for card in cards:
                        title = first_text(card, ("h3", "h2", "[class*=title]", "[class*=name]"))
                        price = parse_price(first_text(card, ("[class*=price]", "[class*=Price]")))
                        if title and price:
                            results.append({"category": category, "product_name": title, "business_name": "Pricepally Market", "location": "Lagos", "unit": infer_unit(title), "min_price": price[0], "max_price": price[1], "source": "pricepally"})
                except (httpx.HTTPError, ValueError) as error:
                    LOGGER.warning("Pricepally search failed for %s: %s", term, error)
                time.sleep(random.uniform(1, 3))
    return results
