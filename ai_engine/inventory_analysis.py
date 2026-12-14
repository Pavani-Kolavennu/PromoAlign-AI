"""Current inventory, demand, and stock risk analysis."""

from __future__ import annotations

from typing import Any

import pandas as pd

try:
    from .data_utils import load_datasets, json_value
except ImportError:  # Supports running this module directly from ai_engine.
    from data_utils import load_datasets, json_value


def analyze_inventory(
    products: pd.DataFrame | None = None,
    inventory_daily: pd.DataFrame | None = None,
    daily_sales: pd.DataFrame | None = None,
    data_dir: str | None = None,
    low_stock_days: float = 7,
    excess_stock_days: float = 45,
) -> list[dict[str, Any]]:
    """Calculate stock status and demand measures for each known product."""
    data = (
        {}
        if all(value is not None for value in (products, inventory_daily, daily_sales))
        else load_datasets(data_dir)
    )
    products = products.copy() if products is not None else data["products"].copy()
    inventory = inventory_daily.copy() if inventory_daily is not None else data["inventory_daily"].copy()
    sales = daily_sales.copy() if daily_sales is not None else data["daily_sales"].copy()
    if "product_id" not in products:
        return []
    products["product_id"] = products["product_id"].astype(str)

    current: dict[str, float] = {}
    daily_demand: dict[str, float] = {}
    if {"product_id", "date", "closing_stock"}.issubset(inventory.columns):
        inventory["product_id"] = inventory["product_id"].astype(str)
        inventory["_date"] = pd.to_datetime(inventory["date"], errors="coerce")
        inventory["_stock"] = pd.to_numeric(inventory["closing_stock"], errors="coerce")
        valid = inventory.dropna(subset=["_date", "_stock"]).copy()
        if "store_id" in valid:
            latest = valid.sort_values("_date").groupby(["product_id", "store_id"], as_index=False).tail(1)
        else:
            latest = valid.sort_values("_date").groupby("product_id", as_index=False).tail(1)
        current = latest.groupby("product_id")["_stock"].sum().to_dict()
        if "units_sold" in valid:
            valid["_units"] = pd.to_numeric(valid["units_sold"], errors="coerce").fillna(0)
            by_day = valid.groupby(["product_id", "_date"])["_units"].sum()
            daily_demand = by_day.groupby(level="product_id").mean().to_dict()

    if not daily_demand and {"product_id", "date", "units_sold"}.issubset(sales.columns):
        sales["product_id"] = sales["product_id"].astype(str)
        sales["_units"] = pd.to_numeric(sales["units_sold"], errors="coerce").fillna(0)
        sales["_date"] = pd.to_datetime(sales["date"], errors="coerce")
        by_day = sales.dropna(subset=["_date"]).groupby(["product_id", "_date"])["_units"].sum()
        daily_demand = by_day.groupby(level="product_id").mean().to_dict()

    records: list[dict[str, Any]] = []
    for product in products.to_dict(orient="records"):
        product_id = str(product["product_id"])
        raw_stock = current.get(product_id, product.get("current_stock"))
        parsed_stock = pd.to_numeric(pd.Series([raw_stock]), errors="coerce").iloc[0]
        stock = float(parsed_stock) if pd.notna(parsed_stock) else None
        demand = max(0.0, float(daily_demand.get(product_id, 0) or 0))
        days_remaining = stock / demand if stock is not None and demand > 0 else None
        if stock is None:
            status, risk, pressure = "Unknown Stock", "Unknown", 0.0
        elif stock <= 0:
            status, risk, pressure = "Out of Stock", "High", 100.0
        elif days_remaining is not None and days_remaining <= low_stock_days:
            status = "Low"
            risk = "High" if days_remaining <= 3 else "Medium"
            pressure = max(0.0, min(100.0, days_remaining / low_stock_days * 35))
        elif days_remaining is not None and days_remaining >= excess_stock_days:
            status, risk, pressure = "Excess", "Low", 100.0
        elif days_remaining is None:
            status, risk, pressure = "Unknown Demand", "Unknown", 0.0
        else:
            status, risk = "Healthy", "Low"
            pressure = min(100.0, max(35.0, (days_remaining - low_stock_days) / (excess_stock_days - low_stock_days) * 100))
        records.append({
            "product_id": product_id,
            "product_name": product.get("product_name"),
            "current_stock": stock,
            "average_daily_demand": demand,
            "predicted_daily_demand": demand,
            "days_of_inventory_remaining": days_remaining,
            "stockout_risk": risk,
            "inventory_status": status,
            "inventory_pressure_score": pressure,
        })
    return [json_value(record) for record in records]


def analyze_inventory_for_product(
    product_id: str,
    products: pd.DataFrame | None = None,
    inventory_daily: pd.DataFrame | None = None,
    daily_sales: pd.DataFrame | None = None,
    data_dir: str | None = None,
) -> dict[str, Any] | None:
    """Return inventory metrics for one product, or ``None`` if unknown."""
    for item in analyze_inventory(products, inventory_daily, daily_sales, data_dir):
        if item["product_id"] == str(product_id):
            return item
    return None
