"""Customer RFM analysis and explainable customer segmentation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

try:
    from .data_utils import load_datasets, json_value
except ImportError:  # Supports running this module directly from ai_engine.
    from data_utils import load_datasets, json_value


def analyze_customers(
    customers: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    products: pd.DataFrame | None = None,
    analysis_date: str | pd.Timestamp | None = None,
    data_dir: str | None = None,
) -> list[dict[str, Any]]:
    """Return one JSON-compatible RFM and segmentation record per customer."""
    data = (
        {}
        if all(value is not None for value in (customers, transactions, products))
        else load_datasets(data_dir)
    )
    customers = customers.copy() if customers is not None else data["customers"].copy()
    transactions = transactions.copy() if transactions is not None else data["transactions"].copy()
    products = products.copy() if products is not None else data["products"].copy()

    if "customer_id" not in customers:
        return []
    customers["customer_id"] = customers["customer_id"].astype(str)

    tx = transactions.copy()
    if {"customer_id", "transaction_datetime"}.issubset(tx.columns):
        tx["customer_id"] = tx["customer_id"].astype(str)
        tx["_date"] = pd.to_datetime(tx["transaction_datetime"], errors="coerce")
        tx["_amount"] = (
            pd.to_numeric(tx["line_revenue"], errors="coerce")
            if "line_revenue" in tx
            else pd.Series(np.nan, index=tx.index)
        )
        if "line_revenue" not in tx:
            price = pd.to_numeric(tx["unit_price"], errors="coerce") if "unit_price" in tx else 0
            quantity = pd.to_numeric(tx["quantity"], errors="coerce") if "quantity" in tx else 0
            tx["_amount"] = price * quantity
        tx["_amount"] = tx["_amount"].fillna(0)
        tx["_quantity"] = (
            pd.to_numeric(tx["quantity"], errors="coerce").fillna(0)
            if "quantity" in tx else 0
        )
        tx = tx.dropna(subset=["_date"])
    else:
        tx = pd.DataFrame(columns=["customer_id", "_date", "_amount", "_quantity"])

    if analysis_date is not None:
        reference_date = pd.Timestamp(analysis_date)
    elif not tx.empty:
        reference_date = tx["_date"].max().normalize()
    else:
        reference_date = pd.Timestamp.today().normalize()

    if not tx.empty:
        grouped = tx.groupby("customer_id").agg(
            recency=("_date", lambda dates: max(0, int((reference_date - dates.max().normalize()).days))),
            frequency=("_date", "count"),
            monetary=("_amount", "sum"),
            average_spending=("_amount", "mean"),
        )
    else:
        grouped = pd.DataFrame(columns=["recency", "frequency", "monetary", "average_spending"])

    preferred_categories: dict[str, list[str]] = {}
    if {"customer_id", "product_id"}.issubset(tx.columns) and {"product_id", "category"}.issubset(products.columns):
        product_categories = products[["product_id", "category"]].drop_duplicates("product_id")
        history = tx.merge(product_categories, on="product_id", how="left")
        history = history.dropna(subset=["category"])
        for customer_id, rows in history.groupby("customer_id"):
            totals = rows.groupby("category")["_quantity"].sum().sort_values(ascending=False)
            preferred_categories[str(customer_id)] = [str(category) for category in totals.index[:3]]

    records: list[dict[str, Any]] = []
    for customer in customers.to_dict(orient="records"):
        customer_id = str(customer["customer_id"])
        rfm = grouped.loc[customer_id].to_dict() if customer_id in grouped.index else {}
        recency = int(rfm.get("recency", 0) or 0)
        frequency = int(rfm.get("frequency", 0) or 0)
        monetary = float(rfm.get("monetary", 0) or 0)
        average_spending = float(rfm.get("average_spending", 0) or 0)
        price_sensitivity = pd.to_numeric(customer.get("price_sensitivity"), errors="coerce")
        price_sensitivity = float(price_sensitivity) if pd.notna(price_sensitivity) else None
        spending_index = pd.to_numeric(customer.get("spending_index"), errors="coerce")

        if frequency == 0:
            existing_segment = customer.get("customer_segment")
            segment = (
                "Occasional"
                if pd.isna(existing_segment) or not str(existing_segment).strip()
                else str(existing_segment)
            )
        elif monetary >= float(grouped["monetary"].quantile(0.8)) and (
            pd.isna(spending_index) or spending_index >= 1.2
        ):
            segment = "Premium"
        elif recency >= max(60, int(grouped["recency"].quantile(0.75))):
            segment = "At Risk"
        elif frequency >= max(2, int(grouped["frequency"].quantile(0.6))):
            segment = "Loyal"
        elif price_sensitivity is not None and price_sensitivity >= 0.65:
            segment = "Budget"
        else:
            segment = "Occasional"

        records.append({
            "customer_id": customer_id,
            "recency": recency,
            "frequency": frequency,
            "monetary": monetary,
            "purchase_frequency": frequency,
            "preferred_categories": preferred_categories.get(
                customer_id,
                [str(customer["preferred_category"])] if pd.notna(customer.get("preferred_category")) else [],
            ),
            "average_spending": average_spending,
            "price_sensitivity": price_sensitivity,
            "segment": segment,
        })
    return [json_value(record) for record in records]


def analyze_customer(
    customer_id: str,
    customers: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    products: pd.DataFrame | None = None,
    data_dir: str | None = None,
) -> dict[str, Any] | None:
    """Return a single customer's analysis, or ``None`` when not found."""
    for customer in analyze_customers(customers, transactions, products, data_dir=data_dir):
        if customer["customer_id"] == str(customer_id):
            return customer
    return None
