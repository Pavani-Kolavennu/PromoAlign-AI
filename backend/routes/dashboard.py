from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Promotion
from ..schemas import DashboardSummaryResponse
from ..services.ai_service import get_dashboard_analytics

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

STATUS_LABELS = {
    "PENDING": "Pending",
    "APPROVED": "Approved",
    "REJECTED": "Rejected",
}


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    payload = get_dashboard_analytics()
    promotions = db.scalars(
        select(Promotion).options(joinedload(Promotion.product))
    ).all()
    promotions_by_id = {promotion.promotion_id: promotion for promotion in promotions}
    payload["kpis"]["active_campaigns"] = sum(
        1
        for promotion in promotions
        if promotion.status == "ACTIVE"
        or (
            promotion.status == "APPROVED"
            and promotion.start_date
            and promotion.end_date
            and promotion.start_date <= date.today() <= promotion.end_date
        )
    )

    for recommendation in payload["recent_recommendations"]:
        promotion = promotions_by_id.get(f"AI-{recommendation['id']}")
        if promotion is not None:
            recommendation["status"] = STATUS_LABELS.get(promotion.status, promotion.status)

    ai_campaigns = []
    for promotion in promotions:
        if not promotion.promotion_id.startswith("AI-"):
            continue
        ai_campaigns.append({
            "id": promotion.promotion_id,
            "campaign_name": f"{promotion.product.product_name} - {promotion.promotion_type or 'AI Promotion'}",
            "product_id": promotion.product_id,
            "product_name": promotion.product.product_name,
            "target_segment": promotion.target_segment,
            "discount_percentage": promotion.discount_percentage,
            "expected_revenue": promotion.expected_revenue,
            "expected_profit": promotion.expected_profit,
            "status": STATUS_LABELS.get(promotion.status, promotion.status),
            "start_date": promotion.start_date.isoformat() if promotion.start_date else None,
            "end_date": promotion.end_date.isoformat() if promotion.end_date else None,
            "date": promotion.start_date.isoformat() if promotion.start_date else None,
        })
    payload["recent_campaigns"] = (
        ai_campaigns + payload["recent_campaigns"]
    )[:5]
    return DashboardSummaryResponse(**payload)
