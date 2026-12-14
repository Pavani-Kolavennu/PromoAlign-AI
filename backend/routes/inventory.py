from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Inventory
from ..schemas import InventoryResponse

router = APIRouter(prefix="/api/inventory", tags=["inventory"])


def _stock_status(stock_quantity: int, reorder_level: int | None) -> str:
    if stock_quantity <= 0:
        return "OUT_OF_STOCK"
    if reorder_level is not None and reorder_level > 0 and stock_quantity < reorder_level:
        return "LOW_STOCK"
    if reorder_level is not None and reorder_level > 0 and stock_quantity > reorder_level * 2:
        return "EXCESS"
    return "NORMAL"


@router.get("", response_model=list[InventoryResponse])
def list_inventory(db: Session = Depends(get_db)) -> list[InventoryResponse]:
    entries = db.scalars(
        select(Inventory).options(joinedload(Inventory.product)).order_by(Inventory.inventory_id)
    ).all()
    return [
        InventoryResponse(
            inventory_id=entry.inventory_id,
            product_id=entry.product_id,
            product_name=entry.product.product_name,
            store=entry.store,
            stock_quantity=entry.stock_quantity,
            reorder_level=entry.reorder_level,
            stock_status=_stock_status(entry.stock_quantity, entry.reorder_level),
        )
        for entry in entries
    ]
