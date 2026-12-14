from fastapi import APIRouter, HTTPException

from ..schemas import CustomerAnalyticsResponse, CustomerRFMResponse
from ..services.ai_service import get_customer_analytics, get_customer_analysis

router = APIRouter(prefix="/api/customers", tags=["customers"])


@router.get("", response_model=CustomerAnalyticsResponse)
def customer_analytics() -> CustomerAnalyticsResponse:
    return CustomerAnalyticsResponse(**get_customer_analytics())


@router.get("/{customer_id}", response_model=CustomerRFMResponse)
def customer_rfm(customer_id: str) -> CustomerRFMResponse:
    analysis = get_customer_analysis(customer_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail=f"Customer '{customer_id}' was not found")
    return CustomerRFMResponse(**analysis)
