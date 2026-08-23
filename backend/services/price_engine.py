"""Price-aware narration helpers with reliable local fallbacks."""

import json
import random
import re
from pathlib import Path
from typing import Any


class PriceEngine:
    """Provides curated Nigerian prices and narrations from local JSON data."""

    data_path = Path(__file__).resolve().parents[1] / "price_data.json"
    legacy_categories = {"building": "building-materials", "market": "food-provisions", "electrical": "solar-electrical-equipment"}

    def __init__(self, db_session: Any = None):
        self.catalog = self._load_catalog()
        self._unused_items: dict[str, list[Any]] = {}

    @classmethod
    def _load_catalog(cls) -> dict[str, dict[str, Any]]:
        with cls.data_path.open(encoding="utf-8") as file:
            return json.load(file)

    def categories(self) -> list[dict[str, Any]]:
        return [
            {"key": key, "label": value["label"], "count": len(value["items"]), "min_price": value["min_price"], "max_price": value["max_price"]}
            for key, value in self.catalog.items()
            if key != "land-property"
        ]

    def _category(self, category: str) -> tuple[str, dict[str, Any]]:
        key = category.strip().lower()
        key = self.legacy_categories.get(key, key)
        if key in self.catalog:
            return key, self.catalog[key]
        for candidate, value in self.catalog.items():
            if value["label"].lower() == key:
                return candidate, value
        raise ValueError(f"Unknown price category: {category}")

    def get_product(self, category: str, fallback_description: str | None = None) -> dict[str, Any]:
        """Return one random curated product and a realistic price."""
        key, category_data = self._category(category)
        # Retain the long-standing fallback used by older integrations.
        # Cycle through a shuffled category catalog before repeating an item.
        # A monthly schedule therefore keeps getting new products instead of
        # selecting one of the same four labels over and over.
        if key not in self._unused_items:
            self._unused_items[key] = list(category_data["items"])
            random.shuffle(self._unused_items[key])
        if not self._unused_items[key]:
            self._unused_items[key] = list(category_data["items"])
            random.shuffle(self._unused_items[key])
        item = "Dangote Cement" if category.strip().lower() == "building" else self._unused_items[key].pop()
        if isinstance(item, dict):
            item_name = item["name"]
            minimum = item.get("min_price", item.get("price", category_data["min_price"]))
            maximum = item.get("max_price", item.get("price", category_data["max_price"]))
        else:
            item_name = item
            minimum = category_data["min_price"]
            maximum = category_data["max_price"]
        product = {
            "product_name": item_name,
            "business_name": f"{category_data['label'].upper()} SUPPLIERS",
            "location": random.choice(("LAGOS", "IBADAN", "ABUJA", "PORT HARCOURT", "BENIN")),
            "unit": category_data["unit"],
            "min_price": minimum,
            "max_price": maximum,
        }
        product["price"] = round(random.uniform(product["min_price"], product["max_price"]), 2)
        return product

    def get_narration_out(self, category: str, name_gen: Any) -> str:
        """Build a business payment narration from a priced product."""
        product = self.get_product(category)
        return f"Ft to {self._business_name(product['business_name'])} {product['location']} - {product['product_name']}"

    def get_narration_in(self, category: str, name_gen: Any) -> str:
        """Build a customer-payment narration from a priced product."""
        product = self.get_product(category)
        return f"Ft from {self._person(name_gen)} - Payment for {product['product_name']}"

    def get_sale_narration(self, category: str, name_gen: Any, fallback_description: str | None = None, appearance: str = "customer-sales") -> tuple[str, float]:
        """Return a customer-sale narration and the corresponding product price."""
        product = self.get_product(category, fallback_description)
        amount = product["price"]
        label = {
            "business-sales": "Business sale of",
            "day-to-day-expenses": "Day-to-day reimbursement for",
            "personal-expenses": "Personal reimbursement for",
        }.get(appearance, "Sale of")
        return (f"Ft from {self._person(name_gen)} - {label} {product['product_name']}", amount)

    def get_restock_narration(self, category: str, fallback_description: str | None = None, appearance: str = "business-restocking") -> tuple[str, float]:
        """Return a supplier-restock narration and the corresponding product price."""
        product = self.get_product(category, fallback_description)
        amount = product["price"]
        label = {
            "business-expenses": "Business expense for",
            "purchase": "Purchase of",
            "day-to-day-expenses": "Day-to-day expense for",
            "personal-expenses": "Personal expense for",
        }.get(appearance, "Restocking")
        return (f"Ft to {self._business_name(product['business_name'])} {product['location']} - {label} {product['product_name']}", amount)

    @staticmethod
    def _person(name_gen: Any) -> str:
        return name_gen.person() if hasattr(name_gen, "person") else name_gen()

    @staticmethod
    def _business_name(value: str) -> str:
        words = value.strip().split()
        return value if len(words) > 2 or re.search(r"DEPOT|STORE|SUPPL|LTD|ENTERPRISE|MARKET|SERVICE", value, re.I) else f"{value} STORES"

    @staticmethod
    def _quantity(category: str, unit: str) -> int:
        if category in {"land-property", "vehicles", "rent-property-income", "investment", "insurance"}:
            return 1
        if "roll" in unit.lower():
            return random.randint(1, 10)
        if category in {"market", "building"} or "bag" in unit.lower():
            return random.randint(1, 50)
        return random.randint(1, 10)
