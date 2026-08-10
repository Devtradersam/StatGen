"""Price-aware narration helpers with reliable local fallbacks."""

import random
import re
from math import ceil
from typing import Any

from sqlalchemy.orm import Session

from models.prices import ScrapedProduct


class PriceEngine:
    """Provides marketplace products for realistic statement narrations."""

    fallback_products: dict[str, dict[str, Any]] = {
        "building": {"product_name": "Dangote Cement", "business_name": "MAINLAND BUILDERS DEPOT", "location": "Lagos", "unit": "50kg bag", "min_price": 9500, "max_price": 11500},
        "electrical": {"product_name": "2.5mm Copper Cable", "business_name": "POWERLINE ELECTRICAL STORES", "location": "Lagos", "unit": "roll", "min_price": 85000, "max_price": 125000},
        "plumbing": {"product_name": "PVC Pressure Pipe", "business_name": "AQUA PLUMBING SUPPLIERS", "location": "Lagos", "unit": "length", "min_price": 4500, "max_price": 9000},
        "electronics": {"product_name": "LED Bulb", "business_name": "BRIGHT TECH STORES", "location": "Lagos", "unit": "piece", "min_price": 2500, "max_price": 6500},
        "market": {"product_name": "Premium Parboiled Rice", "business_name": "LAGOS FOOD MARKET", "location": "Lagos", "unit": "50kg bag", "min_price": 78000, "max_price": 98000},
        "catering": {"product_name": "Large Cooking Pot", "business_name": "CATERING EQUIPMENT STORES", "location": "Lagos", "unit": "piece", "min_price": 35000, "max_price": 65000},
        "timber": {"product_name": "Marine Plywood", "business_name": "TIMBER DEPOT", "location": "Lagos", "unit": "sheet", "min_price": 25000, "max_price": 40000},
        "logistics": {"product_name": "Local Truck Haulage", "business_name": "LAGOS HAULAGE SERVICES", "location": "Lagos", "unit": "trip", "min_price": 45000, "max_price": 120000},
        "services": {"product_name": "Generator Diesel Supply", "business_name": "ENERGY SERVICES", "location": "Lagos", "unit": "litre", "min_price": 1100, "max_price": 1600},
    }

    def __init__(self, db_session: Session | None):
        self.db_session = db_session

    def get_product(self, category: str, fallback_description: str | None = None) -> dict[str, Any]:
        """Return a random stored product, or a Nigerian-market fallback."""
        fallback = self.fallback_products.get(category, self.fallback_products["market"])
        if fallback_description:
            fallback = {
                **fallback,
                "product_name": fallback_description.strip().title(),
                "business_name": f"{fallback_description.strip().upper()} WHOLESALE",
                "unit": "item",
            }
        if self.db_session is None:
            product = fallback.copy()
        else:
            record = self.db_session.query(ScrapedProduct).filter(ScrapedProduct.category == category).order_by(ScrapedProduct.scraped_at.desc()).first()
            product = fallback.copy() if record is None else {"product_name": record.product_name, "business_name": record.business_name, "location": record.location, "unit": record.unit, "min_price": record.min_price, "max_price": record.max_price}
        product["price"] = round(random.uniform(product["min_price"], product["max_price"]), 2)
        return product

    def get_narration_out(self, category: str, name_gen: Any) -> str:
        """Build a business payment narration from a priced product."""
        product = self.get_product(category)
        quantity = self._quantity(category, product["unit"])
        return f"Ft to {self._business_name(product['business_name'])} {product['location']} - {product['product_name']} {quantity} {product['unit']} @ ₦{product['price']:,.2f}/{product['unit']}"

    def get_narration_in(self, category: str, name_gen: Any) -> str:
        """Build a customer-payment narration from a priced product."""
        product = self.get_product(category)
        return f"Ft from {self._person(name_gen)} - Payment for {product['product_name']} supply, {self._quantity(category, product['unit'])} {product['unit']}"

    def get_sale_narration(self, category: str, name_gen: Any, fallback_description: str | None = None) -> tuple[str, float]:
        """Return a customer-sale narration and the corresponding product price."""
        product = self.get_product(category, fallback_description)
        quantity = self._quantity_for_transaction(category, product)
        amount = round(product["price"] * quantity, 2)
        return (f"Ft from {self._person(name_gen)} - Sale of {product['product_name']} ({quantity} {product['unit']})", amount)

    def get_restock_narration(self, category: str, fallback_description: str | None = None) -> tuple[str, float]:
        """Return a supplier-restock narration and the corresponding product price."""
        product = self.get_product(category, fallback_description)
        quantity = self._quantity_for_transaction(category, product)
        amount = round(product["price"] * quantity, 2)
        return (f"Ft to {self._business_name(product['business_name'])} {product['location']} - Restocking {product['product_name']} ({quantity} {product['unit']})", amount)

    @staticmethod
    def _person(name_gen: Any) -> str:
        return name_gen.person() if hasattr(name_gen, "person") else name_gen()

    @staticmethod
    def _business_name(value: str) -> str:
        words = value.strip().split()
        return value if len(words) > 2 or re.search(r"DEPOT|STORE|SUPPL|LTD|ENTERPRISE|MARKET|SERVICE", value, re.I) else f"{value} STORES"

    @staticmethod
    def _quantity(category: str, unit: str) -> int:
        if "roll" in unit.lower():
            return random.randint(1, 10)
        if category in {"market", "building"} or "bag" in unit.lower():
            return random.randint(1, 50)
        return random.randint(1, 10)

    def _quantity_for_transaction(self, category: str, product: dict[str, Any]) -> int:
        """Keep scheduled price entries above the transfer-charge threshold.

        This makes their row count predictable before preview while still
        deriving the entry amount from the scraped unit price.
        """
        quantity = self._quantity(category, product["unit"])
        return max(quantity, ceil(10_000 / product["price"]))
