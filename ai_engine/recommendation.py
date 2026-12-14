"""Explainable hybrid promotion and inventory alignment recommendations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

try:
    from .customer_analysis import analyze_customers
    from .data_utils import load_datasets, json_value
    from .inventory_analysis import analyze_inventory
    from .product_recommendation import recommend_products
    from .sales_prediction import SalesPredictionModel, train_sales_model
except ImportError:  # Supports running this module directly from ai_engine.
    from customer_analysis import analyze_customers
    from data_utils import load_datasets, json_value
    from inventory_analysis import analyze_inventory
    from product_recommendation import recommend_products
    from sales_prediction import SalesPredictionModel, train_sales_model


def generate_promotion_recommendations(
    data_dir: str | None = None,
    products: pd.DataFrame | None = None,
    customers: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    inventory_daily: pd.DataFrame | None = None,
    daily_sales: pd.DataFrame | None = None,
    promotions: pd.DataFrame | None = None,
    campaign_responses: pd.DataFrame | None = None,
    top_n: int | None = None,
    forecast_days: int = 7,
    sales_model: SalesPredictionModel | None = None,
) -> list[dict[str, Any]]:
    """Return recommended promotions, with explicit demand and margin assumptions.

    Expected units sold are capped at current inventory and assume historical daily
    demand continues for ``forecast_days``; no unverified uplift is added.
    """
    data = (
        {}
        if all(value is not None for value in (
            products, customers, transactions, inventory_daily, daily_sales, promotions, campaign_responses,
        ))
        else load_datasets(data_dir)
    )
    products = products.copy() if products is not None else data["products"].copy()
    customers = customers.copy() if customers is not None else data["customers"].copy()
    transactions = transactions.copy() if transactions is not None else data["transactions"].copy()
    inventory_daily = inventory_daily.copy() if inventory_daily is not None else data["inventory_daily"].copy()
    daily_sales = daily_sales.copy() if daily_sales is not None else data["daily_sales"].copy()
    promotions = promotions.copy() if promotions is not None else data["promotions"].copy()
    campaign_responses = campaign_responses.copy() if campaign_responses is not None else data["campaign_responses"].copy()
    if products.empty or "product_id" not in products:
        return []

    customer_analyses = analyze_customers(customers, transactions, products, data_dir=data_dir)
    customer_metrics = {item["customer_id"]: item for item in customer_analyses}
    inventory_metrics = analyze_inventory(products, inventory_daily, daily_sales, data_dir=data_dir)
    inventory_by_product = {item["product_id"]: item for item in inventory_metrics}
    model = sales_model or train_sales_model(
        customers, products, transactions, promotions, campaign_responses, data_dir=data_dir,
    )
    market_demand = np.array([item["predicted_daily_demand"] for item in inventory_metrics], dtype=float)
    positive_demand = market_demand[market_demand > 0]
    demand_ceiling = float(np.percentile(positive_demand, 90)) if positive_demand.size else 0.0
    demand_ceiling = max(demand_ceiling, 1.0)

    tx = transactions.copy()
    if "customer_id" in tx:
        tx["customer_id"] = tx["customer_id"].astype(str)
    if "product_id" in tx:
        tx["product_id"] = tx["product_id"].astype(str)
    purchased = tx.groupby(["customer_id", "product_id"]).size().to_dict() if {
        "customer_id", "product_id"
    }.issubset(tx.columns) else {}
    customer_records = customers.to_dict(orient="records")
    inventory_snapshot = pd.DataFrame([
        {
            "product_id": item["product_id"],
            "date": "2000-01-01",
            "closing_stock": item["current_stock"],
        }
        for item in inventory_metrics if item["current_stock"] is not None
    ])

    results: list[dict[str, Any]] = []
    cross_sell_cache: dict[tuple[str, str], list[str]] = {}
    ordered_products = products.sort_values("product_id").to_dict(orient="records")
    for product in ordered_products:
        product_id = str(product["product_id"])
        price = pd.to_numeric(pd.Series([product.get("selling_price")]), errors="coerce").iloc[0]
        cost = pd.to_numeric(pd.Series([product.get("cost_price")]), errors="coerce").iloc[0]
        if pd.isna(price) or pd.isna(cost) or price <= cost or price <= 0:
            continue
        inv = inventory_by_product.get(product_id, {})
        stock = inv.get("current_stock")
        if stock is None or inv.get("inventory_status") == "Out of Stock" or (stock is not None and stock <= 0):
            continue
        demand = max(0.0, float(inv.get("predicted_daily_demand") or 0))
        status = str(inv.get("inventory_status", "Unknown Demand"))
        pressure = float(inv.get("inventory_pressure_score") or 0)

        if status == "Excess" and demand / demand_ceiling * 100 < 75:
            proposed_discount = 0.25
        elif status == "Low":
            proposed_discount = 0.05
        elif status == "Healthy":
            proposed_discount = 0.08
        else:
            proposed_discount = 0.10
        maximum_profitable_discount = (price - cost) / price - 1e-9
        if maximum_profitable_discount < 0.05:
            continue
        discount = min(0.30, proposed_discount, maximum_profitable_discount)
        discount = float(np.floor(discount * 10_000 + 1e-8) / 10_000)
        if discount < 0.05:
            continue

        candidates: list[tuple[float, dict[str, Any]]] = []
        category = str(product.get("category", ""))
        for customer in customer_records:
            customer_id = str(customer.get("customer_id", ""))
            if not customer_id:
                continue
            category_match = float(str(customer.get("preferred_category", "")) == category and bool(category))
            prior_buys = int(purchased.get((customer_id, product_id), 0))
            affinity = min(1.0, 0.55 * category_match + 0.45 * min(1.0, prior_buys / 3))
            if affinity == 0:
                continue
            candidates.append((affinity, customer))
        candidates.sort(
            key=lambda entry: (entry[0], int(purchased.get((str(entry[1].get("customer_id")), product_id), 0))),
            reverse=True,
        )
        if not candidates:
            continue
        scored_candidates = [
            (
                affinity,
                customer,
                model.predict_probability(str(customer.get("customer_id")), product_id, discount),
            )
            for affinity, customer in candidates[:10]
        ]
        scored_candidates.sort(key=lambda entry: (entry[0], entry[2]), reverse=True)
        affinity, target_customer, probability = scored_candidates[0]
        segment = customer_metrics.get(str(target_customer.get("customer_id")), {}).get("segment")
        if not segment:
            existing_segment = target_customer.get("customer_segment")
            segment = (
                "Occasional"
                if pd.isna(existing_segment) or not str(existing_segment).strip()
                else str(existing_segment)
            )

        # Relative demand distinguishes clearance candidates from high-velocity items.
        demand_score = min(100.0, demand / demand_ceiling * 100) if demand > 0 else 0.0
        unit_profit = price * (1 - discount) - cost
        if unit_profit <= 0:
            continue
        probability = float(np.clip(probability, 0, 1))
        affinity_score = affinity * 100
        profitability_score = min(100.0, max(0.0, (unit_profit / price) * 200))
        score = round(
            0.30 * pressure + 0.30 * affinity_score + 0.20 * demand_score + 0.20 * profitability_score
        )
        if score < 35 or probability < 0.05:
            continue
        expected_units = demand * max(1, int(forecast_days))
        if stock is not None:
            expected_units = min(expected_units, float(stock))
        expected_revenue = price * (1 - discount) * expected_units
        expected_profit = unit_profit * expected_units
        status_reason = {
            "Excess": "excess stock",
            "Low": "limited stock, so the offer is intentionally small",
            "Healthy": "healthy inventory",
            "Unknown Demand": "available stock with limited demand history",
        }.get(status, status.lower())
        reason = (
            f"{status_reason.capitalize()} and affinity for the {category or 'product'} category "
            f"support a {discount:.0%} targeted offer; estimated purchase probability is "
            f"{probability:.0%}. Unit profit remains positive."
        )
        cross_sell_key = (segment, category)
        if cross_sell_key not in cross_sell_cache:
            related = recommend_products(
                str(target_customer.get("customer_id")), customers, products, transactions,
                inventory_snapshot, top_n=3, exclude_purchased=True, data_dir=data_dir,
            )
            cross_sell_cache[cross_sell_key] = [item["product_id"] for item in related]
        results.append({
            "recommendation_id": f"REC{len(results) + 1:03d}",
            "product_id": product_id,
            "product_name": product.get("product_name"),
            "target_segment": segment,
            "recommended_discount": round(discount * 100, 2),
            "purchase_probability": probability,
            "predicted_daily_demand": demand,
            "estimated_units_sold": expected_units,
            "estimated_revenue": expected_revenue,
            "estimated_profit": expected_profit,
            "reason": reason,
            "risk_level": inv.get("stockout_risk", "Unknown"),
            "inventory_status": status,
            "inventory_pressure_score": pressure,
            "recommendation_score": score,
            "cross_sell_product_ids": [
                related_id for related_id in cross_sell_cache[cross_sell_key] if related_id != product_id
            ],
            "assumptions": (
                f"Expected units use {max(1, int(forecast_days))} days of historical average daily demand, "
                "capped at current stock; promotion uplift is not assumed."
            ),
        })
    results.sort(key=lambda item: (-item["recommendation_score"], item["product_id"]))
    if top_n is not None:
        results = results[:max(0, top_n)]
    return [json_value(item) for item in results]


def recommend_promotions(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
    """Alias for callers using a shorter function name."""
    return generate_promotion_recommendations(*args, **kwargs)
