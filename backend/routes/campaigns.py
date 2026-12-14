import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Inventory, Promotion
from ..schemas import CampaignResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


def _campaign_response(promotion: Promotion) -> CampaignResponse:
    if promotion.status == "REJECTED":
        status = "Rejected"
    elif promotion.status == "APPROVED":
        status = "Active" if (
            promotion.start_date
            and promotion.end_date
            and promotion.start_date <= date.today() <= promotion.end_date
        ) else "Approved"
    elif promotion.status in {"EXPIRED", "COMPLETED"}:
        status = "Completed"
    elif promotion.status == "ACTIVE":
        status = "Active"
    else:
        status = "Pending"
    return CampaignResponse(
        id=promotion.promotion_id,
        promotion_id=promotion.promotion_id,
        product_id=promotion.product_id,
        product_name=promotion.product.product_name,
        category=promotion.product.category,
        discount_percentage=promotion.discount_percentage,
        start_date=promotion.start_date,
        end_date=promotion.end_date,
        promotion_type=promotion.promotion_type,
        campaign_name=(
            f"{promotion.product.product_name} - "
            f"{promotion.promotion_type or 'Promotion'}"
        ),
        target_segment=promotion.target_segment,
        expected_revenue=promotion.expected_revenue,
        expected_profit=promotion.expected_profit,
        status=status,
    )


@router.get("", response_model=list[CampaignResponse])
def list_campaigns(db: Session = Depends(get_db)) -> list[CampaignResponse]:
    campaigns = db.scalars(
        select(Promotion).options(joinedload(Promotion.product)).order_by(Promotion.promotion_id)
    ).all()
    return [_campaign_response(campaign) for campaign in campaigns]


def _set_campaign_status(
    campaign_id: str,
    status: str,
    db: Session,
) -> CampaignResponse:
    campaign = db.scalar(
        select(Promotion)
        .options(joinedload(Promotion.product))
        .where(Promotion.promotion_id == campaign_id)
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail=f"Campaign '{campaign_id}' was not found")

    if status == "APPROVED":
        available_stock = db.scalar(
            select(func.coalesce(func.sum(Inventory.stock_quantity), 0)).where(
                Inventory.product_id == campaign.product_id
            )
        ) or 0
        if available_stock <= 0:
            raise HTTPException(
                status_code=409,
                detail="Campaign cannot be approved because the product is out of stock",
            )

    campaign.status = status
    try:
        db.commit()
        db.refresh(campaign)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Could not update campaign %s", campaign_id)
        raise HTTPException(status_code=503, detail="Could not save campaign status") from exc
    return _campaign_response(campaign)


@router.post("/{campaign_id}/approve", response_model=CampaignResponse)
def approve_campaign(campaign_id: str, db: Session = Depends(get_db)) -> CampaignResponse:
    return _set_campaign_status(campaign_id, "APPROVED", db)


@router.post("/{campaign_id}/reject", response_model=CampaignResponse)
def reject_campaign(campaign_id: str, db: Session = Depends(get_db)) -> CampaignResponse:
    return _set_campaign_status(campaign_id, "REJECTED", db)