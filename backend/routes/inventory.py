import math

from fastapi import APIRouter

from ..schemas import InventoryResponse
from ..services.ai_service import get_inventory_analytics

router = APIRouter(prefix="/api/inventory", tags=["inventory"])

STATUS_LABELS = {
    "Healthy": "In Stock",
    "Low": "Low Stock",
    "Excess": "Excess Stock",
    "Out of Stock": "Out of Stock",
    "Unknown Stock": "Unknown",
    "Unknown Demand": "Unknown",
}


@router.get("", response_model=list[InventoryResponse])
def list_inventory() -> list[InventoryResponse]:
    records = get_inventory_analytics()
    result = []
    for item in records:
        demand = float(item["average_daily_demand"] or 0)
        reorder_point = math.ceil(demand * 7)
        result.append(
            InventoryResponse(
                product_id=item["product_id"],
                product_name=item["product_name"] or item["product_id"],
                current_stock=item["current_stock"],
                reorder_point=reorder_point,
                stock_status=STATUS_LABELS.get(
                    item["inventory_status"], item["inventory_status"]
                ),
                average_daily_demand=demand,
                days_remaining=item["days_of_inventory_remaining"],
            )
        )
    return result
