from fastapi import APIRouter, Depends
from sqlalchemy import case, distinct, func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Customer, DailySales, Inventory, Product, Promotion
from ..schemas import DashboardSummaryResponse

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    low_stock = Inventory.stock_quantity < Inventory.reorder_level
    excess_stock = (
        (Inventory.reorder_level > 0)
        & (Inventory.stock_quantity > Inventory.reorder_level * 2)
    )
    return DashboardSummaryResponse(
        total_customers=db.scalar(select(func.count()).select_from(Customer)) or 0,
        total_products=db.scalar(select(func.count()).select_from(Product)) or 0,
        total_sales_revenue=db.scalar(select(func.coalesce(func.sum(DailySales.revenue), 0.0))) or 0.0,
        total_inventory_units=db.scalar(
            select(func.coalesce(func.sum(Inventory.stock_quantity), 0))
        )
        or 0,
        low_stock_product_count=db.scalar(
            select(func.count(distinct(case((low_stock, Inventory.product_id)))))
        )
        or 0,
        excess_stock_product_count=db.scalar(
            select(func.count(distinct(case((excess_stock, Inventory.product_id)))))
        )
        or 0,
        total_campaigns=db.scalar(select(func.count()).select_from(Promotion)) or 0,
    )