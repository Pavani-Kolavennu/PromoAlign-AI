import logging
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Inventory, Product, Promotion
from ..schemas import (
    ProductRecommendationResponse,
    PurchaseProbabilityResponse,
    RecommendationResponse,
    SalesModelMetricsResponse,
)
from ..services.ai_service import (
    get_datasets,
    get_inventory_analytics,
    get_product_recommendations,
    get_promotion_recommendations,
    get_purchase_probability,
    get_sales_model,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])

STATUS_LABELS = {
    "PENDING": "Pending",
    "APPROVED": "Approved",
    "REJECTED": "Rejected",
}


def _recommendation_response(
    item: dict,
    stock_by_product: dict[str, float],
    status: str = "Pending",
) -> RecommendationResponse:
    return RecommendationResponse(
        id=item["recommendation_id"],
        product_id=item["product_id"],
        product_name=item["product_name"] or item["product_id"],
        product_category=item.get("product_category"),
        recommended_segment=item["target_segment"],
        suggested_discount=item["recommended_discount"],
        estimated_revenue=item["estimated_revenue"],
        estimated_profit=item["estimated_profit"],
        purchase_probability=item["purchase_probability"],
        predicted_daily_demand=item["predicted_daily_demand"],
        available_stock=stock_by_product.get(item["product_id"], 0),
        risk_level=item["risk_level"],
        recommendation_score=item["recommendation_score"],
        cross_sell_product_ids=item["cross_sell_product_ids"],
        assumptions=item["assumptions"],
        reason=item["reason"],
        status=status,
    )


def _recommendation_items() -> tuple[list[dict], dict[str, float]]:
    items = get_promotion_recommendations()
    inventory = get_inventory_analytics()
    products = get_datasets()["products"]
    categories = (
        products.drop_duplicates("product_id").set_index("product_id")["category"].to_dict()
        if {"product_id", "category"}.issubset(products.columns)
        else {}
    )
    for item in items:
        item["product_category"] = categories.get(item["product_id"])
    stock_by_product = {
        item["product_id"]: float(item["current_stock"] or 0) for item in inventory
    }
    return items, stock_by_product


@router.get("", response_model=list[RecommendationResponse])
def list_recommendations(db: Session = Depends(get_db)) -> list[RecommendationResponse]:
    items, stock_by_product = _recommendation_items()
    promotion_ids = [f"AI-{item['recommendation_id']}" for item in items]
    saved = db.scalars(
        select(Promotion).where(Promotion.promotion_id.in_(promotion_ids))
    ).all() if promotion_ids else []
    saved_statuses = {item.promotion_id: STATUS_LABELS.get(item.status, item.status) for item in saved}
    return [
        _recommendation_response(
            item,
            stock_by_product,
            saved_statuses.get(f"AI-{item['recommendation_id']}", "Pending"),
        )
        for item in items
    ]


@router.get("/model", response_model=SalesModelMetricsResponse)
def sales_model_metrics() -> SalesModelMetricsResponse:
    model = get_sales_model()
    return SalesModelMetricsResponse(
        trained=model.trained,
        training_rows=model.training_rows,
        train_rows=model.train_rows,
        test_rows=model.test_rows,
        split_strategy=model.split_strategy,
        holdout_start_date=model.holdout_start_date,
        train_class_counts=model.train_class_counts,
        test_class_counts=model.test_class_counts,
        metrics=model.metrics,
        fallback_reason=model.fallback_reason,
    )


@router.get("/products", response_model=list[ProductRecommendationResponse])
def product_recommendations(
    customer_id: str = Query(..., min_length=1),
    top_n: int = Query(default=5, ge=1, le=20),
) -> list[ProductRecommendationResponse]:
    customers = get_datasets()["customers"]
    if "customer_id" not in customers or not customers["customer_id"].astype(str).eq(customer_id).any():
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' was not found")
    return [
        ProductRecommendationResponse(**item)
        for item in get_product_recommendations(customer_id, top_n)
    ]


@router.get("/purchase-probability", response_model=PurchaseProbabilityResponse)
def purchase_probability(
    customer_id: str = Query(..., min_length=1),
    product_id: str = Query(..., min_length=1),
    discount_percent: float = Query(default=0, ge=0, le=100),
) -> PurchaseProbabilityResponse:
    data = get_datasets()
    customer_ids = data["customers"].get("customer_id")
    product_ids = data["products"].get("product_id")
    if customer_ids is None or not customer_ids.astype(str).eq(customer_id).any():
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' was not found")
    if product_ids is None or not product_ids.astype(str).eq(product_id).any():
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' was not found")
    probability = get_purchase_probability(customer_id, product_id, discount_percent)
    return PurchaseProbabilityResponse(
        customer_id=customer_id,
        product_id=product_id,
        discount_percent=discount_percent,
        purchase_probability=probability,
    )


def _set_recommendation_status(
    recommendation_id: str,
    status: str,
    db: Session,
) -> RecommendationResponse:
    items, stock_by_product = _recommendation_items()
    item = next(
        (candidate for candidate in items if candidate["recommendation_id"] == recommendation_id),
        None,
    )
    if item is None:
        raise HTTPException(
            status_code=404,
            detail=f"Recommendation '{recommendation_id}' was not found",
        )

    product = db.get(Product, item["product_id"])
    if product is None:
        raise HTTPException(status_code=404, detail="Recommended product was not found in the database")
    if status == "APPROVED":
        stock = db.scalar(
            select(func.coalesce(func.sum(Inventory.stock_quantity), 0)).where(
                Inventory.product_id == item["product_id"]
            )
        ) or 0
        if stock <= 0:
            raise HTTPException(status_code=409, detail="Cannot approve a promotion for an out-of-stock product")
        discount = float(item["recommended_discount"])
        if not 5 <= discount <= 30:
            raise HTTPException(status_code=409, detail="Recommendation discount is outside the 5%-30% range")
        if (
            product.selling_price is None
            or product.cost_price is None
            or product.selling_price * (1 - discount / 100) <= product.cost_price
        ):
            raise HTTPException(status_code=409, detail="Recommendation does not preserve positive unit profit")

    promotion_id = f"AI-{recommendation_id}"
    promotion = db.get(Promotion, promotion_id)
    if promotion is None:
        promotion = Promotion(promotion_id=promotion_id, product_id=item["product_id"])
        db.add(promotion)
    promotion.product_id = item["product_id"]
    promotion.discount_percentage = float(item["recommended_discount"])
    promotion.start_date = date.today() if status == "APPROVED" else None
    promotion.end_date = date.today() + timedelta(days=30) if status == "APPROVED" else None
    promotion.promotion_type = "Personalized AI Promotion"
    promotion.target_segment = item["target_segment"]
    promotion.expected_revenue = float(item["estimated_revenue"])
    promotion.expected_profit = float(item["estimated_profit"])
    promotion.status = status

    try:
        db.commit()
        db.refresh(promotion)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Could not save recommendation status for %s", recommendation_id)
        raise HTTPException(status_code=503, detail="Could not save recommendation status") from exc

    return _recommendation_response(
        item,
        stock_by_product,
        STATUS_LABELS[status],
    )


@router.post("/{recommendation_id}/approve", response_model=RecommendationResponse)
def approve_recommendation(
    recommendation_id: str,
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    return _set_recommendation_status(recommendation_id, "APPROVED", db)


@router.post("/{recommendation_id}/reject", response_model=RecommendationResponse)
def reject_recommendation(
    recommendation_id: str,
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    return _set_recommendation_status(recommendation_id, "REJECTED", db)
