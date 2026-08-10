"""Jiji Nigeria listing scraper."""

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


def scrape_jiji(custom_terms: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
    """Fetch up to ten non-negotiable listings per Jiji search term."""
    results: list[dict[str, Any]] = []
    with httpx.Client(headers=HEADERS, timeout=20, follow_redirects=True) as client:
        for category, terms in {**CATEGORY_TERMS, **(custom_terms or {})}.items():
            for term in terms:
                try:
                    response = client.get(f"https://jiji.ng/search?query={quote_plus(term)}")
                    response.raise_for_status()
                    cards = BeautifulSoup(response.text, "lxml").select("article, [class*=b-list-advert], [class*=listing]")[:10]
                    for card in cards:
                        title = first_text(card, ("h4", "h3", "[class*=title]"))
                        price = parse_price(first_text(card, ("[class*=price]", "[class*=Price]")))
                        if title and price:
                            results.append({"category": category, "product_name": title, "business_name": first_text(card, ("[class*=seller]", "[class*=Seller]"), title.split()[0]), "location": first_text(card, ("[class*=location]", "[class*=Location]"), "Lagos"), "unit": infer_unit(title), "min_price": price[0], "max_price": price[1], "source": "jiji"})
                except (httpx.HTTPError, ValueError) as error:
                    LOGGER.warning("Jiji search failed for %s: %s", term, error)
                time.sleep(random.uniform(1, 3))
    return results
