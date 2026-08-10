"""Shared parsing helpers for marketplace price scrapers."""

import re
from typing import Iterable


CATEGORY_TERMS: dict[str, list[str]] = {
    "electrical": ["electrical cable 2.5mm", "armoured cable", "PVC cable wire Nigeria"],
    "building": ["cement bag Nigeria", "iron rod", "roofing sheet", "granite gravel"],
    "plumbing": ["PVC pipe Nigeria", "water tank", "gate valve Nigeria"],
    "electronics": ["inverter Nigeria", "stabilizer", "LED bulb", "ceiling fan Nigeria"],
    "market": ["rice 50kg bag", "palm oil keg", "frozen chicken carton"],
    "catering": ["canopy hire Lagos", "cooking pot large", "take away pack"],
    "timber": ["plywood Nigeria", "mahogany timber", "pine wood plank"],
    "logistics": ["truck haulage Lagos", "dispatch rider Lagos"],
    "services": ["generator diesel Lagos", "DSTV subscription", "gym membership Lagos"],
}

PRICEPALLY_TERMS: dict[str, list[str]] = {
    "market": ["rice", "beans", "yam", "palm oil", "chicken", "beef", "fish"],
    "catering": ["cooking oil", "seasoning", "take away pack", "cooking pot"],
}


def custom_category(description: str) -> str:
    """Create a stable database category for a user-entered product search."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", description.strip().lower()).strip("-")
    return f"custom:{cleaned[:60] or 'product'}"


def parse_price(value: str) -> tuple[float, float] | None:
    """Parse a naira amount or range; non-numeric/negotiable prices are ignored."""
    if not value or "negotiable" in value.lower():
        return None
    values = [float(item.replace(",", "")) for item in re.findall(r"(?:₦|NGN|N)?\s*([\d,]+(?:\.\d{1,2})?)", value, re.I)]
    if not values:
        return None
    return min(values), max(values)


def infer_unit(product_name: str) -> str:
    """Infer a practical unit from marketplace product text."""
    text = product_name.lower()
    for unit, patterns in {"50kg bag": ("50kg", "bag"), "carton": ("carton",), "roll": ("roll",), "keg": ("keg",), "kg": (" kg", "/kg"), "litre": ("litre", "liter", " ltr"), "sheet": ("sheet",), "length": ("pipe", "length")}.items():
        if any(pattern in text for pattern in patterns):
            return unit
    return "piece"


def first_text(card, selectors: Iterable[str], default: str = "") -> str:
    """Return the first non-empty text matching any CSS selector."""
    for selector in selectors:
        element = card.select_one(selector)
        if element and element.get_text(" ", strip=True):
            return element.get_text(" ", strip=True)
    return default
