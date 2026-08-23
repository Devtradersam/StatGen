"""Endpoints for the local curated price catalog."""

from fastapi import APIRouter, HTTPException, Query

from services.price_engine import PriceEngine

router = APIRouter(prefix="/api/prices", tags=["Prices"])


@router.get("/status")
def price_status():
    """Return the locally available catalog categories and entry count."""
    categories = PriceEngine(None).categories()
    return {"total": sum(item["count"] for item in categories), "by_category": {item["key"]: item["count"] for item in categories}, "categories": categories, "source": "local curated JSON"}


@router.get("/categories")
def price_categories():
    """List every category available to statement price rules."""
    return PriceEngine(None).categories()


@router.get("/sample")
def price_sample(category: str, direction: str = Query(default="inflow", pattern="^(inflow|outflow)$")):
    """Return a random narration and price from one local category."""
    engine = PriceEngine(None)
    try:
        product = engine.get_product(category)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    prefix = "Ft from CUSTOMER" if direction == "inflow" else f"Ft to {product['business_name']}"
    return {"category": category, "product_name": product["product_name"], "price": product["price"], "unit": product["unit"], "narration": f"{prefix} / {product['product_name']} at {product['location']}"}


@router.get("/products")
def products(category: str, limit: int = Query(default=20, ge=1, le=100)):
    """List curated products in one category for the catalog preview."""
    engine = PriceEngine(None)
    try:
        key, value = engine._category(category)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    def product_row(item):
        if isinstance(item, dict):
            price = item.get("price")
            return {
                "category": key, "product_name": item["name"],
                "business_name": f"{value['label'].upper()} SUPPLIERS", "location": "Nigeria", "unit": value["unit"],
                "min_price": item.get("min_price", price), "max_price": item.get("max_price", price),
                "source": "local curated JSON",
            }
        return {"category": key, "product_name": item, "business_name": f"{value['label'].upper()} SUPPLIERS", "location": "Nigeria", "unit": value["unit"], "min_price": value["min_price"], "max_price": value["max_price"], "source": "local curated JSON"}

    return [product_row(item) for item in value["items"][:limit]]
