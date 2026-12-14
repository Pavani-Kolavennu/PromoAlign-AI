from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product
from ..schemas import ProductResponse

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
    responses = []
    for product in products:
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
                selling_price=product.selling_price,
                cost_price=product.cost_price,
                profit_margin=margin,
            )
        )
    return responses