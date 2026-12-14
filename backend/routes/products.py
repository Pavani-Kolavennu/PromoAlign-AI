import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product
from ..schemas import ProductResponse
from ..services.ai_service import get_inventory_analytics

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductResponse])
def list_products(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProductResponse]:
    statement = select(Product)
    if category:
        statement = statement.where(func.lower(Product.category) == category.strip().lower())
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                Product.product_name.ilike(pattern),
                Product.product_id.ilike(pattern),
                Product.category.ilike(pattern),
                Product.brand.ilike(pattern),
            )
        )
    products = db.scalars(statement.order_by(Product.product_name)).all()
    stock_by_product = {
        item["product_id"]: item for item in get_inventory_analytics()
    }
    responses = []
    for product in products:
        inventory = stock_by_product.get(product.product_id, {})
        current_stock = float(inventory.get("current_stock") or 0)
        demand = float(inventory.get("average_daily_demand") or 0)
        if current_stock <= 0:
            stock_status = "Out of Stock"
        elif inventory.get("inventory_status") == "Low":
            stock_status = "Low Stock"
        elif inventory.get("inventory_status") == "Excess":
            stock_status = "Excess Stock"
        else:
            stock_status = "In Stock"
        margin = product.profit_margin
        if margin is None and product.selling_price and product.cost_price is not None:
            margin = (
                (product.selling_price - product.cost_price) / product.selling_price * 100
            )
        responses.append(
            ProductResponse(
                product_id=product.product_id,
                product_name=product.product_name,
                category=product.category,
                brand=product.brand,
                available_stock=current_stock,
                reorder_point=math.ceil(demand * 7),
                stock_status=stock_status,
                selling_price=product.selling_price,
                cost_price=product.cost_price,
                profit_margin=margin,
            )
        )
    return responses