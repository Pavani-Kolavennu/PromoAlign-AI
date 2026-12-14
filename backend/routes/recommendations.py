import importlib
import logging
from collections import Counter
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Customer, DailySales, Inventory, Product
from ..schemas import RecommendationResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _ai_recommendations(payload: dict[str, Any]) -> list[dict[str, Any]] | None:
    try:
        module = importlib.import_module("ai_engine.recommendation")
    except ImportError:
        logger.info("AI recommendation module is unavailable; using backend fallback")
        return None
    generator = getattr(module, "generate_recommendations", None)
    if not callable(generator):
        logger.info("AI recommendation module has no generate_recommendations interface")
        return None
    try:
        result = generator(
            products=payload["products"],
            inventory=payload["inventory"],
            sales=payload["sales"],
        )
        if isinstance(result, list) and all(isinstance(item, dict) for item in result):
            return result
        logger.warning("AI recommendation module returned an invalid result; using fallback")
    except Exception:
        logger.exception("AI recommendation module failed; using backend fallback")
    return None


def _fallback_recommendations(
    products: list[Product],
    stock: dict[str, tuple[int, int]],
    demand: dict[str, int],
    segments: Counter[tuple[str | None, str | None]],
) -> list[RecommendationResponse]:
    positive_demands = [amount for amount in demand.values() if amount > 0]
    median_demand = sorted(positive_demands)[len(positive_demands) // 2] if positive_demands else 0
    recommendations = []

    def product_priority(product: Product) -> tuple[int, float]:
        margin = 0.0
        if product.selling_price and product.selling_price > 0 and product.cost_price is not None:
            margin = max(0.0, product.selling_price - product.cost_price) / product.selling_price
        return demand.get(product.product_id, 0), margin

    ranked_products = sorted(products, key=product_priority, reverse=True)

    for product in ranked_products:
        if product.selling_price is None or product.selling_price <= 0 or product.cost_price is None:
            continue
        current_stock, reorder_level = stock.get(product.product_id, (0, 0))
        if current_stock <= 0 or current_stock <= reorder_level:
            continue

        recent_demand = demand.get(product.product_id, 0)
        if recent_demand == 0:
            demand_level = "LOW"
        elif recent_demand >= median_demand * 2:
            demand_level = "HIGH"
        elif recent_demand >= median_demand:
            demand_level = "MEDIUM"
        else:
            demand_level = "LOW"

        margin_percent = max(
            0.0,
            (product.selling_price - product.cost_price) / product.selling_price * 100,
        )
        discount = min(10.0, margin_percent)
        discounted_price = max(
            product.cost_price,
            product.selling_price * (1 - discount / 100),
        )
        estimated_units = min(current_stock, max(1, round(recent_demand / 30 * 7)))
        estimated_revenue = estimated_units * discounted_price
        estimated_profit = estimated_units * (discounted_price - product.cost_price)
        category_segments = Counter(
            {
                segment: count
                for (category, segment), count in segments.items()
                if category and product.category and category.lower() == product.category.lower()
            }
        )
        target_segment = category_segments.most_common(1)[0][0] if category_segments else "All Customers"
        expected_weekly_demand = max(1, round(recent_demand / 30 * 7))
        if current_stock < expected_weekly_demand:
            risk = "HIGH"
        elif current_stock < expected_weekly_demand * 2:
            risk = "MEDIUM"
        else:
            risk = "LOW"

        recommendations.append(
            RecommendationResponse(
                product_id=product.product_id,
                product_name=product.product_name,
                category=product.category,
                current_stock=current_stock,
                demand_level=demand_level,
                recommended_discount=round(discount, 2),
                target_customer_segment=target_segment,
                estimated_revenue=round(estimated_revenue, 2),
                estimated_profit=round(estimated_profit, 2),
                recommendation_reason=(
                    f"{demand_level.lower().capitalize()} demand with {current_stock} units in stock; "
                    "the discount preserves the product's cost floor."
                ),
                risk_level=risk,
            )
        )
    return recommendations


@router.get("", response_model=list[RecommendationResponse])
def list_recommendations(db: Session = Depends(get_db)) -> list[RecommendationResponse]:
    products = db.scalars(select(Product)).all()
    inventory_rows = db.execute(
        select(
            Inventory.product_id,
            func.coalesce(func.sum(Inventory.stock_quantity), 0),
            func.coalesce(func.sum(Inventory.reorder_level), 0),
        ).group_by(Inventory.product_id)
    ).all()
    stock = {product_id: (int(quantity), int(reorder)) for product_id, quantity, reorder in inventory_rows}

    latest_sales_date = db.scalar(select(func.max(DailySales.sales_date)))
    demand: dict[str, int] = {}
    if latest_sales_date:
        recent_sales = db.execute(
            select(DailySales.product_id, func.sum(DailySales.units_sold))
            .where(DailySales.sales_date >= latest_sales_date - timedelta(days=29))
            .group_by(DailySales.product_id)
        ).all()
        demand = {product_id: int(units or 0) for product_id, units in recent_sales}
    segment_rows = db.execute(
        select(Customer.preferred_category, Customer.customer_segment)
    ).all()
    segments = Counter(segment_rows)

    ai_payload = {
        "products": [
            {
                "product_id": product.product_id,
                "product_name": product.product_name,
                "category": product.category,
                "cost_price": product.cost_price,
                "selling_price": product.selling_price,
            }
            for product in products
        ],
        "inventory": [
            {"product_id": product_id, "stock_quantity": quantity, "reorder_level": reorder}
            for product_id, (quantity, reorder) in stock.items()
        ],
        "sales": [{"product_id": product_id, "units_sold": units} for product_id, units in demand.items()],
    }
    ai_results = _ai_recommendations(ai_payload)
    if ai_results is not None:
        try:
            parsed_results = [RecommendationResponse.parse_obj(item) for item in ai_results]
            products_by_id = {product.product_id: product for product in products}
            for recommendation in parsed_results:
                product = products_by_id.get(recommendation.product_id)
                current_stock, reorder_level = stock.get(recommendation.product_id, (0, 0))
                if (
                    product is None
                    or current_stock <= 0
                    or current_stock <= reorder_level
                    or product.cost_price is None
                    or product.selling_price is None
                    or recommendation.recommended_discount < 0
                    or recommendation.recommended_discount > 100
                    or product.selling_price
                    * (1 - recommendation.recommended_discount / 100)
                    < product.cost_price - 1e-8
                ):
                    raise ValueError("AI recommendation violates stock or cost-floor requirements")
            return parsed_results
        except (TypeError, ValueError):
            logger.exception("AI recommendations did not match the API response contract; using fallback")

    return _fallback_recommendations(products, stock, demand, segments)
