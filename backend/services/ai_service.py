"""Cached adapters between the CSV-backed AI engine and the API routes."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from functools import lru_cache
from threading import Lock
from typing import Any

import pandas as pd

from ai_engine.customer_analysis import analyze_customers
from ai_engine.data_utils import json_value, load_datasets
from ai_engine.inventory_analysis import analyze_inventory
from ai_engine.product_recommendation import recommend_products
from ai_engine.recommendation import generate_promotion_recommendations
from ai_engine.sales_prediction import SalesPredictionModel, train_sales_model

SEGMENT_COLORS = {
    "Premium": "#4f46e5",
    "Loyal": "#2563eb",
    "Budget": "#059669",
    "Occasional": "#f59e0b",
    "At Risk": "#ef4444",
}
_sales_model_lock = Lock()


@lru_cache(maxsize=1)
def get_datasets() -> dict[str, pd.DataFrame]:
    return load_datasets()


@lru_cache(maxsize=1)
def _train_cached_sales_model() -> SalesPredictionModel:
    data = get_datasets()
    return train_sales_model(
        customers=data["customers"],
        products=data["products"],
        transactions=data["transactions"],
        promotions=data["promotions"],
        campaign_responses=data["campaign_responses"],
    )


def get_sales_model() -> SalesPredictionModel:
    with _sales_model_lock:
        return _train_cached_sales_model()


def get_customer_analytics() -> dict[str, Any]:
    data = get_datasets()
    customers = data["customers"].copy()
    transactions = data["transactions"].copy()
    products = data["products"].copy()
    analyses = analyze_customers(customers, transactions, products)
    if not analyses:
        return {
            "summary": {
                "total_customers": 0,
                "average_order_value": 0,
                "repeat_purchase_rate": 0,
                "active_segments": 0,
            },
            "segments": [],
            "purchase_behaviour": [],
            "preferred_categories": [],
        }

    customer_segments = {
        str(item["customer_id"]): str(item.get("segment") or "Occasional")
        for item in analyses
    }
    counts = Counter(customer_segments.values())
    tx = transactions.copy()
    if {"customer_id", "transaction_id"}.issubset(tx.columns):
        tx["customer_id"] = tx["customer_id"].astype(str)
        order_rows = tx.drop_duplicates(["customer_id", "transaction_id"])
        order_counts = order_rows.groupby("customer_id")["transaction_id"].nunique()
        customer_orders = order_counts.to_dict()
        if "line_revenue" in tx:
            tx["_revenue"] = pd.to_numeric(tx["line_revenue"], errors="coerce").fillna(0)
        elif {"unit_price", "quantity"}.issubset(tx.columns):
            tx["_revenue"] = (
                pd.to_numeric(tx["unit_price"], errors="coerce").fillna(0)
                * pd.to_numeric(tx["quantity"], errors="coerce").fillna(0)
            )
        else:
            tx["_revenue"] = 0.0
        order_values = tx.groupby(["customer_id", "transaction_id"])["_revenue"].sum()
        average_by_customer = order_values.groupby(level="customer_id").mean()
        average_order_value = float(order_values.mean()) if not order_values.empty else 0.0
        repeat_rate = (
            float(order_counts.gt(1).sum() / len(customers) * 100)
            if len(customers) else 0.0
        )
    else:
        customer_orders = {}
        average_by_customer = pd.Series(dtype=float)
        average_order_value = 0.0
        repeat_rate = 0.0
        order_rows = pd.DataFrame()
        tx["_revenue"] = pd.Series(dtype=float)

    response_rates: dict[str, float] = {}
    responses = data["campaign_responses"]
    if {"customer_id", "converted"}.issubset(responses.columns):
        response_data = responses.copy()
        response_data["customer_id"] = response_data["customer_id"].astype(str)
        response_data["_segment"] = response_data["customer_id"].map(customer_segments)
        response_data["_converted"] = pd.to_numeric(
            response_data["converted"], errors="coerce"
        )
        valid = response_data.dropna(subset=["_segment", "_converted"])
        response_rates = valid.groupby("_segment")["_converted"].mean().to_dict()

    total_customers = len(analyses)
    segment_rows = []
    for segment, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        segment_customers = [
            customer_id for customer_id, label in customer_segments.items()
            if label == segment
        ]
        frequencies = [
            customer_orders[customer_id] for customer_id in segment_customers
            if customer_id in customer_orders
        ]
        quarter_count = 1.0
        if "transaction_datetime" in transactions and not transactions.empty:
            dates = pd.to_datetime(transactions["transaction_datetime"], errors="coerce").dropna()
            if not dates.empty:
                quarter_count = max(1.0, (dates.max() - dates.min()).days / 90)
        aov_values = [
            float(average_by_customer[customer_id])
            for customer_id in segment_customers
            if customer_id in average_by_customer.index
        ]
        rate = response_rates.get(segment)
        responsiveness = (
            "Unknown"
            if rate is None
            else f"{'High' if rate >= 0.3 else 'Moderate' if rate >= 0.15 else 'Low'} ({rate:.0%})"
        )
        segment_rows.append({
            "id": segment.lower().replace(" ", "-"),
            "segment_name": segment,
            "customer_count": int(count),
            "percentage": round(count / total_customers * 100, 1),
            "purchase_frequency": round(
                sum(frequencies) / len(frequencies) / quarter_count, 1
            ) if frequencies else 0,
            "average_order_value": round(
                sum(aov_values) / len(aov_values), 2
            ) if aov_values else 0,
            "preferred_categories": list(dict.fromkeys(
                category
                for item in analyses
                if item.get("segment") == segment
                for category in item.get("preferred_categories", [])
            ))[:3],
            "promo_responsiveness": responsiveness,
            "color": SEGMENT_COLORS.get(segment, "#64748b"),
        })

    category_rows = []
    if {"product_id", "category"}.issubset(products.columns) and {
        "product_id", "quantity"
    }.issubset(transactions.columns):
        category_data = transactions.merge(
            products[["product_id", "category"]].drop_duplicates("product_id"),
            on="product_id",
            how="left",
        )
        category_data["_quantity"] = pd.to_numeric(
            category_data["quantity"], errors="coerce"
        ).fillna(0)
        category_totals = category_data.groupby("category")["_quantity"].sum()
        max_quantity = float(category_totals.max()) if not category_totals.empty else 0
        category_rows = [
            {
                "category": str(category),
                "affinity_score": round(float(quantity) / max_quantity * 100, 1)
                if max_quantity else 0,
                "purchase_count": int(quantity),
            }
            for category, quantity in category_totals.sort_values(
                ascending=False
            ).items()
        ]

    purchase_behaviour = []
    if not order_rows.empty and "transaction_datetime" in transactions:
        orders = transactions.copy()
        orders["customer_id"] = orders["customer_id"].astype(str)
        orders["_date"] = pd.to_datetime(
            orders["transaction_datetime"], errors="coerce"
        )
        orders["_segment"] = orders["customer_id"].map(customer_segments)
        orders = orders.dropna(subset=["_date", "_segment"]).drop_duplicates(
            ["customer_id", "transaction_id"]
        )
        orders["_month"] = orders["_date"].dt.to_period("M")
        orders["_cohort"] = orders["_segment"].map(
            lambda value: (
                "high_value" if value == "Premium"
                else "discount_seekers" if value == "Budget"
                else "regular"
            )
        )
        monthly = orders.groupby(["_month", "_cohort"])["transaction_id"].nunique().unstack(
            fill_value=0
        )
        for month, row in monthly.sort_index().tail(12).iterrows():
            purchase_behaviour.append({
                "month": month.strftime("%b %y"),
                "high_value": int(row.get("high_value", 0)),
                "regular": int(row.get("regular", 0)),
                "discount_seekers": int(row.get("discount_seekers", 0)),
            })

    return {
        "summary": {
            "total_customers": int(total_customers),
            "average_order_value": round(average_order_value, 2),
            "repeat_purchase_rate": round(repeat_rate, 1),
            "active_segments": int(len(segment_rows)),
        },
        "segments": segment_rows,
        "purchase_behaviour": purchase_behaviour,
        "preferred_categories": category_rows,
    }


@lru_cache(maxsize=1)
def _customer_analyses_by_id() -> dict[str, dict[str, Any]]:
    data = get_datasets()
    analyses = analyze_customers(
        data["customers"], data["transactions"], data["products"]
    )
    return {item["customer_id"]: item for item in analyses}


def get_customer_analysis(customer_id: str) -> dict[str, Any] | None:
    record = _customer_analyses_by_id().get(str(customer_id))
    return deepcopy(record) if record is not None else None


def get_inventory_analytics() -> list[dict[str, Any]]:
    data = get_datasets()
    return analyze_inventory(
        products=data["products"],
        inventory_daily=data["inventory_daily"],
        daily_sales=data["daily_sales"],
    )


@lru_cache(maxsize=1)
def _cached_promotion_recommendations() -> tuple[dict[str, Any], ...]:
    data = get_datasets()
    recommendations = generate_promotion_recommendations(
        products=data["products"],
        customers=data["customers"],
        transactions=data["transactions"],
        inventory_daily=data["inventory_daily"],
        daily_sales=data["daily_sales"],
        promotions=data["promotions"],
        campaign_responses=data["campaign_responses"],
        sales_model=get_sales_model(),
    )
    return tuple(recommendations)


def get_promotion_recommendations() -> list[dict[str, Any]]:
    return deepcopy(list(_cached_promotion_recommendations()))


def get_product_recommendations(
    customer_id: str, top_n: int = 5
) -> list[dict[str, Any]]:
    data = get_datasets()
    return recommend_products(
        customer_id=customer_id,
        customers=data["customers"],
        products=data["products"],
        transactions=data["transactions"],
        inventory=data["inventory_daily"],
        top_n=top_n,
        exclude_purchased=True,
    )


def get_purchase_probability(
    customer_id: str, product_id: str, discount_percent: float = 0
) -> float:
    return get_sales_model().predict_probability(
        customer_id, product_id, discount_percent / 100
    )


def get_dashboard_analytics() -> dict[str, Any]:
    data = get_datasets()
    sales = data["daily_sales"].copy()
    products = data["products"].copy()
    inventory = get_inventory_analytics()
    customers = data["customers"]
    campaigns = data["promotions"].copy()

    if {"product_id", "date"}.issubset(sales.columns):
        sales["_date"] = pd.to_datetime(sales["date"], errors="coerce")
        sales["_revenue"] = pd.to_numeric(
            sales.get("revenue", pd.Series(0, index=sales.index)), errors="coerce"
        ).fillna(0)
        sales["_orders"] = pd.to_numeric(
            sales.get("transaction_count", pd.Series(0, index=sales.index)),
            errors="coerce",
        ).fillna(0)
        sales["_units"] = pd.to_numeric(
            sales.get("units_sold", pd.Series(0, index=sales.index)),
            errors="coerce",
        ).fillna(0)
        monthly_data = sales.dropna(subset=["_date"]).copy()
        monthly_data["_month"] = monthly_data["_date"].dt.to_period("M")
        monthly = monthly_data.groupby("_month").agg(
            revenue=("_revenue", "sum"),
            orders=("_orders", "sum"),
        ).sort_index().tail(12)
        sales_total = float(sales["_revenue"].sum())
    else:
        monthly_data = pd.DataFrame()
        monthly = pd.DataFrame(columns=["revenue", "orders"])
        sales_total = 0.0

    responses = data["campaign_responses"].copy()
    if {"exposure_date", "converted"}.issubset(responses.columns):
        responses["_date"] = pd.to_datetime(responses["exposure_date"], errors="coerce")
        responses["_converted"] = pd.to_numeric(responses["converted"], errors="coerce")
        responses["_purchase_amount"] = pd.to_numeric(
            responses.get("purchase_amount", pd.Series(0, index=responses.index)),
            errors="coerce",
        ).fillna(0)
        promo_sales_by_month = responses.loc[responses["_converted"] == 1].groupby(
            responses.loc[responses["_converted"] == 1, "_date"].dt.to_period("M")
        )["_purchase_amount"].sum()
    else:
        promo_sales_by_month = pd.Series(dtype=float)

    sales_performance = [
        {
            "period": month.strftime("%b %y"),
            "revenue": round(float(row["revenue"]), 2),
            "promo_sales": round(float(promo_sales_by_month.get(month, 0)), 2),
            "orders": int(row["orders"]),
        }
        for month, row in monthly.iterrows()
    ]

    category_performance = []
    if not monthly_data.empty and "product_id" in products and "category" in products:
        categorized_sales = monthly_data.merge(
            products[["product_id", "category"]].drop_duplicates("product_id"),
            on="product_id",
            how="left",
        )
        categories = categorized_sales.groupby("category").agg(
            revenue=("_revenue", "sum"), units=("_units", "sum")
        ).sort_values("revenue", ascending=False)
        category_performance = [
            {
                "category": str(category),
                "revenue": round(float(row["revenue"]), 2),
                "units_sold": int(row["units"]),
            }
            for category, row in categories.iterrows()
        ]

    status_counts = Counter(
        item.get("inventory_status", "Unknown") for item in inventory
    )
    inventory_status = [
        {"status": "In Stock", "count": int(status_counts.get("Healthy", 0)), "color": "#10b981"},
        {"status": "Excess Stock", "count": int(status_counts.get("Excess", 0)), "color": "#6366f1"},
        {"status": "Low Stock", "count": int(status_counts.get("Low", 0)), "color": "#f59e0b"},
        {"status": "Out of Stock", "count": int(status_counts.get("Out of Stock", 0)), "color": "#ef4444"},
    ]

    today = pd.Timestamp.today().normalize()
    active_campaigns = 0
    recent_campaigns = []
    if not campaigns.empty:
        products_by_id = (
            products.set_index("product_id")["product_name"].to_dict()
            if {"product_id", "product_name"}.issubset(products.columns)
            else {}
        )
        campaigns["_start"] = pd.to_datetime(campaigns.get("start_date"), errors="coerce")
        campaigns["_end"] = pd.to_datetime(campaigns.get("end_date"), errors="coerce")
        active_campaigns = int(
            (campaigns["_start"].le(today) & campaigns["_end"].ge(today)).sum()
        )
        recent = campaigns.sort_values("_start", ascending=False, na_position="last").head(5)
        for row in recent.to_dict(orient="records"):
            start = pd.to_datetime(row.get("start_date"), errors="coerce")
            end = pd.to_datetime(row.get("end_date"), errors="coerce")
            recent_campaigns.append({
                "id": str(row.get("promotion_id", "")),
                "campaign_name": str(row.get("promotion_type") or "Promotion"),
                "product_id": str(row.get("product_id", "")),
                "product_name": products_by_id.get(str(row.get("product_id")), "Unknown Product"),
                "target_segment": row.get("target_segment"),
                "discount_percentage": row.get("discount_pct"),
                "expected_revenue": None,
                "expected_profit": None,
                "status": (
                    "Active" if pd.notna(start) and pd.notna(end) and start <= today <= end
                    else "Completed" if pd.notna(end) and end < today
                    else "Pending"
                ),
                "start_date": start.date().isoformat() if pd.notna(start) else None,
                "end_date": end.date().isoformat() if pd.notna(end) else None,
                "date": start.date().isoformat() if pd.notna(start) else None,
            })

    promotions = get_promotion_recommendations()
    recent_recommendations = [
        {
            "id": item["recommendation_id"],
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "recommended_segment": item["target_segment"],
            "suggested_discount": item["recommended_discount"],
            "estimated_revenue": round(float(item["estimated_revenue"]), 2),
            "estimated_profit": round(float(item["estimated_profit"]), 2),
            "risk_level": item["risk_level"],
            "status": "Pending",
            "reason": item["reason"],
        }
        for item in promotions[:5]
    ]

    revenue_change = None
    if len(monthly) >= 2:
        previous = float(monthly.iloc[-2]["revenue"])
        current = float(monthly.iloc[-1]["revenue"])
        if previous:
            revenue_change = round((current - previous) / previous * 100, 1)

    return json_value({
        "kpis": {
            "total_revenue": round(sales_total, 2),
            "total_revenue_change": revenue_change,
            "total_customers": int(len(customers)),
            "total_products": int(len(products)),
            "low_stock_alerts": int(status_counts.get("Low", 0) + status_counts.get("Out of Stock", 0)),
            "active_campaigns": active_campaigns,
        },
        "sales_performance": sales_performance,
        "inventory_status": inventory_status,
        "category_performance": category_performance,
        "recent_recommendations": recent_recommendations,
        "recent_campaigns": recent_campaigns,
    })
