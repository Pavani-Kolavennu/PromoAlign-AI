from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Customer
from ..schemas import CustomerResponse

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.get("", response_model=list[CustomerResponse])
def list_customers(
    customer_segment: str | None = Query(default=None),
    city: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[Customer]:
    statement = select(Customer)
    if customer_segment:
        statement = statement.where(
            func.lower(Customer.customer_segment) == customer_segment.strip().lower()
        )
    if city:
        statement = statement.where(func.lower(Customer.city) == city.strip().lower())
    return db.scalars(statement.order_by(Customer.customer_id)).all()
