import logging
import math
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CampaignResponse, Customer, DailySales, Inventory, Product, Promotion

logger = logging.getLogger(__name__)
DATA_DIRECTORY = Path(__file__).resolve().parents[2] / "data"


def _find_csv(filename: str) -> Path | None:
    direct_path = DATA_DIRECTORY / filename
    if direct_path.is_file():
        return direct_path
    matches = sorted(DATA_DIRECTORY.rglob(filename))
    return matches[0] if matches else None


def _read_csv(filename: str) -> pd.DataFrame | None:
    path = _find_csv(filename)
    if path is None:
        logger.warning("Optional CSV file %s was not found; skipping its import", filename)
        return None
    try:
        frame = pd.read_csv(path)
        logger.info("Read %s with %d rows and columns %s", path, len(frame), list(frame.columns))
        return frame
    except (OSError, pd.errors.ParserError, UnicodeError, ValueError):
        logger.exception("Could not read CSV file %s; skipping its import", path)
        return None


def _text(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    result = str(value).strip()
    return result or None


def _number(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _percentage(value: Any) -> float | None:
    parsed = _number(value)
    if parsed is not None and 0 <= parsed <= 1:
        return parsed * 100
    return parsed


def _integer(value: Any) -> int | None:
    parsed = _number(value)
    return int(parsed) if parsed is not None and parsed.is_integer() else None


def _date(value: Any) -> date | None:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    text_value = _text(value)
    if text_value is None:
        return None
    if text_value.lower() in {"1", "true", "yes", "y"}:
        return True
    if text_value.lower() in {"0", "false", "no", "n"}:
        return False
    return None


def _commit_new_rows(
    db: Session,
    model: type,
    records: list[dict[str, Any]],
    key_field: str,
) -> int:
    if not records:
        return 0
    existing = set(db.scalars(select(getattr(model, key_field))).all())
    fresh_records = []
    seen = set(existing)
    for record in records:
        key = record[key_field]
        if key not in seen:
            fresh_records.append(record)
            seen.add(key)
    db.add_all([model(**record) for record in fresh_records])
    db.commit()
    return len(fresh_records)


def _average_order_values(transactions: pd.DataFrame | None) -> dict[str, float]:
    if transactions is None:
        return {}
    required = {"customer_id", "transaction_id", "line_revenue"}
    if not required.issubset(transactions.columns):
        logger.warning("transactions.csv is missing columns needed to calculate average order value")
        return {}
    rows = transactions[["customer_id", "transaction_id", "line_revenue"]].copy()
    rows["line_revenue"] = pd.to_numeric(rows["line_revenue"], errors="coerce")
    rows = rows.dropna(subset=["customer_id", "transaction_id", "line_revenue"])
    if rows.empty:
        return {}
    order_totals = rows.groupby(["customer_id", "transaction_id"], as_index=False)["line_revenue"].sum()
    averages = order_totals.groupby("customer_id")["line_revenue"].mean()
    return {str(customer_id): float(value) for customer_id, value in averages.items()}


def _import_customers(db: Session, frame: pd.DataFrame | None, average_orders: dict[str, float]) -> None:
    if frame is None:
        return
    records = []
    for row in frame.to_dict(orient="records"):
        customer_id = _text(row.get("customer_id"))
        if not customer_id:
            continue
        records.append(
            {
                "customer_id": customer_id,
                "age": _text(row.get("age", row.get("age_group"))),
                "gender": _text(row.get("gender")),
                "city": _text(row.get("city")),
                "customer_segment": _text(row.get("customer_segment")),
                "preferred_category": _text(row.get("preferred_category")),
                "average_order_value": average_orders.get(customer_id),
            }
        )
    try:
        count = _commit_new_rows(db, Customer, records, "customer_id")
        logger.info("Imported %d new customers", count)
    except Exception:
        db.rollback()
        logger.exception("Customer CSV import failed")


def _import_products(db: Session, frame: pd.DataFrame | None) -> None:
    if frame is None:
        return
    records = []
    for row in frame.to_dict(orient="records"):
        product_id = _text(row.get("product_id"))
        product_name = _text(row.get("product_name"))
        if not product_id or not product_name:
            continue
        records.append(
            {
                "product_id": product_id,
                "product_name": product_name,
                "category": _text(row.get("category")),
                "brand": _text(row.get("brand")),
                "cost_price": _number(row.get("cost_price")),
                "selling_price": _number(row.get("selling_price")),
                "profit_margin": _number(row.get("profit_margin_pct", row.get("profit_margin"))),
            }
        )
    try:
        count = _commit_new_rows(db, Product, records, "product_id")
        logger.info("Imported %d new products", count)
    except Exception:
        db.rollback()
        logger.exception("Product CSV import failed")


def _import_daily_sales(db: Session, frame: pd.DataFrame | None) -> None:
    if frame is None:
        return
    totals: dict[tuple[str, date], dict[str, Any]] = {}
    for row in frame.to_dict(orient="records"):
        product_id = _text(row.get("product_id"))
        sales_date = _date(row.get("sales_date", row.get("date")))
        units_sold = _integer(row.get("units_sold"))
        revenue = _number(row.get("revenue"))
        if not product_id or sales_date is None or units_sold is None or revenue is None:
            continue
        key = (product_id, sales_date)
        if key not in totals:
            totals[key] = {
                "product_id": product_id,
                "sales_date": sales_date,
                "units_sold": 0,
                "revenue": 0.0,
            }
        totals[key]["units_sold"] += units_sold
        totals[key]["revenue"] += revenue

    records = list(totals.values())
    try:
        existing_keys = set(
            db.execute(select(DailySales.product_id, DailySales.sales_date)).all()
        )
        fresh_records = [
            record
            for record in records
            if (record["product_id"], record["sales_date"]) not in existing_keys
        ]
        db.add_all([DailySales(**record) for record in fresh_records])
        db.commit()
        logger.info("Imported %d new daily sales records", len(fresh_records))
    except Exception:
        db.rollback()
        logger.exception("Daily sales CSV import failed")


def _import_inventory(db: Session, frame: pd.DataFrame | None) -> None:
    if frame is None:
        return
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in frame.to_dict(orient="records"):
        product_id = _text(row.get("product_id"))
        store = _text(row.get("store", row.get("store_id")))
        updated_date = _date(row.get("last_updated", row.get("date")))
        stock_quantity = _integer(row.get("stock_quantity", row.get("closing_stock")))
        if not product_id or not store or updated_date is None or stock_quantity is None:
            continue
        key = (product_id, store)
        record = {
            "product_id": product_id,
            "store": store,
            "stock_quantity": max(0, stock_quantity),
            "reorder_level": max(0, _integer(row.get("reorder_level")) or 0),
            "last_updated": datetime.combine(updated_date, time.min),
        }
        if key not in latest or record["last_updated"] >= latest[key]["last_updated"]:
            latest[key] = record

    try:
        existing = {
            (entry.product_id, entry.store): entry
            for entry in db.scalars(select(Inventory)).all()
        }
        inserted = 0
        updated = 0
        for key, record in latest.items():
            entry = existing.get(key)
            if entry is None:
                db.add(Inventory(**record))
                inserted += 1
            elif entry.last_updated is None or record["last_updated"] >= entry.last_updated:
                entry.stock_quantity = record["stock_quantity"]
                entry.reorder_level = record["reorder_level"]
                entry.last_updated = record["last_updated"]
                updated += 1
        db.commit()
        logger.info("Imported %d inventory rows and refreshed %d current rows", inserted, updated)
    except Exception:
        db.rollback()
        logger.exception("Inventory CSV import failed")


def _import_promotions(db: Session, frame: pd.DataFrame | None) -> None:
    if frame is None:
        return
    today = date.today()
    records = []
    for row in frame.to_dict(orient="records"):
        promotion_id = _text(row.get("promotion_id"))
        product_id = _text(row.get("product_id"))
        if not promotion_id or not product_id:
            continue
        start_date = _date(row.get("start_date"))
        end_date = _date(row.get("end_date"))
        if start_date and end_date and start_date <= today <= end_date:
            status = "ACTIVE"
        elif start_date and start_date > today:
            status = "UPCOMING"
        else:
            status = "EXPIRED"
        records.append(
            {
                "promotion_id": promotion_id,
                "product_id": product_id,
                "discount_percentage": _percentage(
                    row.get("discount_pct", row.get("discount_percentage"))
                ),
                "start_date": start_date,
                "end_date": end_date,
                "promotion_type": _text(row.get("promotion_type")),
                "target_segment": _text(row.get("target_segment")),
                "status": status,
            }
        )
    try:
        count = _commit_new_rows(db, Promotion, records, "promotion_id")
        logger.info("Imported %d new promotions", count)
    except Exception:
        db.rollback()
        logger.exception("Promotion CSV import failed")


def _import_campaign_responses(db: Session, frame: pd.DataFrame | None) -> None:
    if frame is None:
        return
    records = []
    for row in frame.to_dict(orient="records"):
        response_id = _text(row.get("response_id", row.get("exposure_id")))
        customer_id = _text(row.get("customer_id"))
        promotion_id = _text(row.get("promotion_id"))
        clicked = _boolean(row.get("clicked"))
        purchased = _boolean(row.get("purchased", row.get("converted")))
        if not response_id or not customer_id or not promotion_id or clicked is None or purchased is None:
            continue
        records.append(
            {
                "response_id": response_id,
                "customer_id": customer_id,
                "promotion_id": promotion_id,
                "clicked": clicked,
                "purchased": purchased,
                "response_date": _date(row.get("response_date", row.get("exposure_date"))),
            }
        )
    try:
        count = _commit_new_rows(db, CampaignResponse, records, "response_id")
        logger.info("Imported %d new campaign responses", count)
    except Exception:
        db.rollback()
        logger.exception("Campaign response CSV import failed")


def import_csv_data(db: Session) -> None:
    transactions = _read_csv("transactions.csv")
    average_orders = _average_order_values(transactions)
    _import_customers(db, _read_csv("customers.csv"), average_orders)
    _import_products(db, _read_csv("products.csv"))
    _import_daily_sales(db, _read_csv("daily_sales.csv"))
    _import_inventory(db, _read_csv("inventory_daily.csv"))
    _import_promotions(db, _read_csv("promotions.csv"))
    _import_campaign_responses(db, _read_csv("campaign_responses.csv"))
