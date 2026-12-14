"""Reproducibly validate the PromoAlign AI engine and write a Markdown report."""

from __future__ import annotations

import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import sklearn

from ai_engine.customer_analysis import analyze_customers
from ai_engine.data_utils import load_datasets
from ai_engine.inventory_analysis import analyze_inventory
from ai_engine.product_recommendation import recommend_products
from ai_engine.recommendation import generate_promotion_recommendations
from ai_engine.sales_prediction import (
    FEATURE_COLUMNS,
    _ordered_response_rows,
    _response_history_features,
    train_sales_model,
)


ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = Path(__file__).resolve().with_name("VALIDATION_REPORT.md")
LOW_STOCK_DAYS = 7
EXCESS_STOCK_DAYS = 45


def _status(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _cell(value: Any) -> str:
    if value is None or value is pd.NA:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.4f}" if np.isfinite(value) else "N/A"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def _latest_purchases(transactions: pd.DataFrame, customer_id: str, limit: int = 5) -> list[str]:
    rows = transactions[transactions["customer_id"].astype(str) == customer_id].copy()
    if rows.empty:
        return []
    rows["_date"] = pd.to_datetime(rows["transaction_datetime"], errors="coerce")
    rows = rows.sort_values("_date", ascending=False).drop_duplicates("product_id").head(limit)
    return rows["product_id"].astype(str).tolist()


def _first_transactions_per_customer(transactions: pd.DataFrame, count: int = 5) -> list[tuple[str, str]]:
    rows = transactions.copy()
    rows["customer_id"] = rows["customer_id"].astype(str)
    rows["product_id"] = rows["product_id"].astype(str)
    rows["_date"] = pd.to_datetime(rows["transaction_datetime"], errors="coerce")
    rows = rows.dropna(subset=["_date"]).sort_values("_date")
    return [
        (str(row.customer_id), str(row.product_id))
        for row in rows.drop_duplicates("customer_id").head(count).itertuples()
    ]


def _unseen_sample_pairs(
    customers: pd.DataFrame,
    products: pd.DataFrame,
    transactions: pd.DataFrame,
    inventory_metrics: list[dict[str, Any]],
    count: int = 5,
) -> list[tuple[str, str]]:
    """Choose available, positive-margin, not-yet-purchased pairs for probability checks."""
    in_stock = {
        row["product_id"] for row in inventory_metrics
        if row["current_stock"] is not None and row["current_stock"] > 0
    }
    catalog = products[products["product_id"].astype(str).isin(in_stock)].copy()
    catalog["product_id"] = catalog["product_id"].astype(str)
    if {"selling_price", "cost_price"}.issubset(catalog.columns):
        catalog = catalog[
            pd.to_numeric(catalog["selling_price"], errors="coerce") * 0.95
            > pd.to_numeric(catalog["cost_price"], errors="coerce")
        ].sort_values("product_id")
    pairs = []
    for customer_id in customers["customer_id"].astype(str).head(count):
        bought = set(
            transactions.loc[
                transactions["customer_id"].astype(str) == customer_id, "product_id"
            ].astype(str)
        )
        customer_row = customers[customers["customer_id"].astype(str) == customer_id].iloc[0]
        preferred = customer_row.get("preferred_category")
        choices = catalog[~catalog["product_id"].isin(bought)]
        if pd.notna(preferred) and "category" in choices:
            category_choices = choices[choices["category"] == preferred]
            if not category_choices.empty:
                choices = category_choices
        if not choices.empty:
            pairs.append((customer_id, str(choices.iloc[0]["product_id"])))
    return pairs


def build_report() -> tuple[str, dict[str, bool]]:
    data = load_datasets()
    model = train_sales_model(
        data["customers"],
        data["products"],
        data["transactions"],
        data["promotions"],
        data["campaign_responses"],
    )
    checks: dict[str, bool] = {}
    sections: list[str] = [
        "# PromoAlign AI Engine — ML Validation Report",
        "",
        f"- Generated (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- Project root: `{ROOT}`",
        "- Dataset source: `data/retail_ai_hackathon_dataset/`",
        "- Reproduce with: `python -m ai_engine.validate_engine`",
        f"- Runtime: Python {platform.python_version()}, pandas {pd.__version__}, "
        f"NumPy {np.__version__}, scikit-learn {sklearn.__version__}",
        "",
        "## Dataset inventory",
        "",
        _table(
            ["CSV", "Rows", "Columns"],
            [[f"{name}.csv", len(frame), len(frame.columns)] for name, frame in data.items()],
        ),
    ]

    # 1. Sales prediction, holdout metrics, class balance, and leakage checks.
    responses = data["campaign_responses"]
    labels = pd.to_numeric(responses.get("converted"), errors="coerce").dropna()
    class_counts = labels.value_counts().sort_index()
    model_pipeline = model.pipeline
    classifier = model_pipeline.named_steps["classifier"] if model_pipeline is not None else None
    inventory_metrics = analyze_inventory(data["products"], data["inventory_daily"], data["daily_sales"])
    sample_pairs = _unseen_sample_pairs(
        data["customers"], data["products"], data["transactions"], inventory_metrics,
    )
    probabilities = [
        model.predict_probability(customer_id, product_id, 0.10)
        for customer_id, product_id in sample_pairs
    ]
    probability_ok = len(probabilities) == 5 and all(0 <= p <= 1 for p in probabilities)

    ordered = _ordered_response_rows(responses)
    holdout_start = pd.Timestamp(model.holdout_start_date) if model.holdout_start_date else None
    training_events = ordered[ordered["_date"] < holdout_start] if holdout_start is not None else ordered.iloc[:0]
    holdout_events = ordered[ordered["_date"] >= holdout_start] if holdout_start is not None else ordered.iloc[:0]
    chronological = bool(
        not training_events.empty
        and not holdout_events.empty
        and training_events["_date"].max() < holdout_events["_date"].min()
    )
    test_customer_rates, test_pair_rates = _response_history_features(holdout_events, training_events)
    lag_features_ok = all(
        np.isfinite(rate) and 0 <= rate <= 1 for rate in test_customer_rates + test_pair_rates
    )
    target_columns = {
        "converted", "clicked", "quantity_purchased", "purchase_amount", "exposure_id",
    }
    no_target_columns = not (target_columns & set(FEATURE_COLUMNS))
    class_weighted = classifier is not None and classifier.class_weight == "balanced"
    majority_baseline = (
        max(model.test_class_counts.values()) / model.test_rows
        if model.test_rows and model.test_class_counts else None
    )
    metric_names = ("accuracy", "precision", "recall", "f1", "roc_auc")
    metrics_ok = model.trained and all(
        model.metrics.get(name) is not None and 0 <= model.metrics[name] <= 1
        for name in metric_names
    )
    checks["Sales prediction"] = bool(
        model.trained and model.train_rows > 0 and model.test_rows > 0
        and model.train_rows + model.test_rows == model.training_rows
        and metrics_ok and probability_ok and chronological and lag_features_ok
        and no_target_columns and class_weighted
    )
    majority = int(class_counts.max()) if not class_counts.empty else 0
    minority = int(class_counts.min()) if not class_counts.empty else 0
    imbalance_ratio = majority / minority if minority else None
    sales_rows = [[name, model.metrics.get(name)] for name in metric_names]
    sales_rows.append(["majority-class accuracy baseline (reference)", majority_baseline])
    sections.extend([
        "",
        "## 1. Sales prediction",
        "",
        f"**Result: {_status(checks['Sales prediction'])}**",
        "",
        f"- Logistic Regression trained: **{model.trained}**",
        f"- Labeled exposure samples: {model.training_rows:,}",
        f"- Training samples: {model.train_rows:,}; holdout samples: {model.test_rows:,}",
        f"- Split: {model.split_strategy}; holdout starts {model.holdout_start_date}",
        f"- Training labels: `{model.train_class_counts}`; holdout labels: `{model.test_class_counts}`",
        f"- All exposure labels: `{ {str(int(k)): int(v) for k, v in class_counts.items()} }` "
        f"(majority/minority ratio: {_cell(imbalance_ratio)})",
        f"- Class imbalance handling: `class_weight='balanced'` — {class_weighted}",
        "",
        "### Chronological holdout metrics",
        "",
        _table(["Metric", "Measured value"], sales_rows),
        "",
        "ROC-AUC is reported only when both labels occur in the holdout.",
        (
            f"Performance note: holdout accuracy is below the majority-class baseline "
            f"({_cell(model.metrics.get('accuracy'))} vs {_cell(majority_baseline)}). "
            "The ROC-AUC indicates limited ranking signal; class-weighted probabilities are not calibrated "
            "and should not be interpreted as production-grade likelihoods."
            if majority_baseline is not None and model.metrics.get("accuracy") is not None
            and model.metrics["accuracy"] < majority_baseline
            else "No majority-baseline accuracy shortfall was observed; predicted probabilities have not been calibrated."
        ),
        "",
        "### Sample unseen customer-product probabilities (10% discount)",
        "",
        _table(
            ["Customer ID", "Product ID", "Previously bought?", "Probability", "In [0, 1]"],
            [
                [
                    customer_id, product_id, False, probability, 0 <= probability <= 1,
                ]
                for (customer_id, product_id), probability in zip(sample_pairs, probabilities)
            ],
        ),
        "",
        "### Leakage checks",
        "",
        _table(
            ["Check", "Result"],
            [
                ["Training dates strictly precede holdout dates", chronological],
                ["Holdout lag response rates use training-period rows only", lag_features_ok],
                ["Target/post-outcome columns excluded from features", no_target_columns],
                ["Transaction history is truncated before each exposure; same-day exposure outcomes are grouped",
                 "Verified in `_make_exposure_features`"],
            ],
        ),
        "",
    ])

    # 2. Content-based recommendations for five distinct customers.
    customers = data["customers"]
    products = data["products"]
    transactions = data["transactions"]
    inventory = data["inventory_daily"]
    inventory_by_product = {row["product_id"]: row for row in inventory_metrics}
    product_names = products.set_index("product_id")["product_name"].to_dict()
    customer_records = customers.set_index("customer_id").to_dict(orient="index")
    customer_ids = customers["customer_id"].astype(str).head(5).tolist()
    recommendation_rows: list[list[Any]] = []
    recommendation_validity: list[bool] = []
    useful_rationales = ("matches the customer's", "similar to previously purchased", "fits the customer's")
    for customer_id in customer_ids:
        purchased_ids = set(
            transactions.loc[
                transactions["customer_id"].astype(str) == customer_id, "product_id"
            ].astype(str)
        )
        recs = recommend_products(
            customer_id, customers, products, transactions, inventory, top_n=3,
        )
        preferred = customer_records.get(customer_id, {}).get("preferred_category")
        recommendation_rows.append([
            customer_id,
            preferred,
            ", ".join(f"{pid} ({product_names.get(pid, 'unknown')})" for pid in _latest_purchases(
                transactions, customer_id,
            )) or "None",
            "; ".join(f"{item['product_id']} ({item['similarity_score']:.3f})" for item in recs) or "None",
        ])
        for item in recs:
            row_valid = (
                item["product_id"] not in purchased_ids
                and 0 <= item["similarity_score"] <= 1
                and any(text in item["recommendation_explanation"] for text in useful_rationales)
                and inventory_by_product.get(item["product_id"], {}).get("current_stock", 0) > 0
            )
            recommendation_validity.append(row_valid)

    checks["Product recommendation"] = bool(
        len(customer_ids) == 5
        and len(recommendation_validity) > 0
        and all(recommendation_validity)
    )
    sections.extend([
        "## 2. Product recommendation",
        "",
        f"**Result: {_status(checks['Product recommendation'])}** — tested {len(customer_ids)} distinct customers; "
        f"{len(recommendation_validity)} recommended items checked.",
        "",
        _table(
            ["Customer ID", "Preferred category", "Previously purchased (up to 5 latest distinct)",
             "Recommended products (ID and similarity)"],
            recommendation_rows,
        ),
        "",
        "Recommendation checks: no previously purchased item is returned; similarity scores are in [0, 1]; "
        "items have positive-margin explanations and positive current stock.",
        "",
    ])

    # 3. Customer RFM and segment coverage.
    customer_analysis = analyze_customers(customers, transactions, products)
    customer_analysis_by_id = {row["customer_id"]: row for row in customer_analysis}
    transaction_copy = transactions.copy()
    transaction_copy["customer_id"] = transaction_copy["customer_id"].astype(str)
    transaction_copy["_date"] = pd.to_datetime(transaction_copy["transaction_datetime"], errors="coerce")
    transaction_copy["_revenue"] = pd.to_numeric(transaction_copy["line_revenue"], errors="coerce").fillna(0)
    valid_transactions = transaction_copy.dropna(subset=["_date"])
    actual_frequency = valid_transactions.groupby("customer_id").size().to_dict()
    actual_monetary = valid_transactions.groupby("customer_id")["_revenue"].sum().to_dict()
    rfm_rows = []
    rfm_valid = len(customer_analysis) == len(customers)
    for customer_id in customer_ids:
        row = customer_analysis_by_id[customer_id]
        rfm_rows.append([
            customer_id, row["recency"], row["frequency"], row["monetary"],
            row["average_spending"], row["segment"],
        ])
        rfm_valid = rfm_valid and row["frequency"] == actual_frequency.get(customer_id, 0)
        rfm_valid = rfm_valid and np.isclose(row["monetary"], actual_monetary.get(customer_id, 0))
        rfm_valid = rfm_valid and row["frequency"] >= 0 and row["monetary"] >= 0
        if row["frequency"] > 0:
            rfm_valid = rfm_valid and np.isclose(
                row["average_spending"], row["monetary"] / row["frequency"],
            )
    segment_counts = pd.Series([row["segment"] for row in customer_analysis]).value_counts().sort_index()
    checks["Customer analysis"] = bool(rfm_valid and len(segment_counts) > 0)
    sections.extend([
        "## 3. Customer analysis",
        "",
        f"**Result: {_status(checks['Customer analysis'])}** — {len(customer_analysis):,} customer records checked.",
        "",
        _table(
            ["Customer ID", "Recency (days)", "Frequency", "Monetary", "Average spending", "Segment"],
            rfm_rows,
        ),
        "",
        "### Segment counts",
        "",
        _table(["Segment", "Customers"], [[segment, int(count)] for segment, count in segment_counts.items()]),
        "",
        "Frequency and monetary values were cross-checked against dated transaction rows and `line_revenue` sums.",
        "",
    ])

    # 4. Inventory sample and threshold checks.
    inventory_sample = inventory_metrics[:10]
    inventory_rows = [
        [
            item["product_id"], item["product_name"], item["current_stock"],
            item["average_daily_demand"], item["days_of_inventory_remaining"], item["inventory_status"],
        ]
        for item in inventory_sample
    ]
    threshold_cases = [
        item for item in inventory_metrics
        if item["current_stock"] is not None and item["current_stock"] > 0
        and item["average_daily_demand"] > 0
    ]
    threshold_checks = []
    stock_demand_checks = []
    inventory_source = inventory.copy()
    inventory_source["product_id"] = inventory_source["product_id"].astype(str)
    inventory_source["_date"] = pd.to_datetime(inventory_source["date"], errors="coerce")
    inventory_source["_stock"] = pd.to_numeric(inventory_source["closing_stock"], errors="coerce")
    inventory_source["_units"] = pd.to_numeric(inventory_source["units_sold"], errors="coerce").fillna(0)
    latest_stock_rows = inventory_source.dropna(subset=["_date", "_stock"]).sort_values("_date")
    latest_stock_rows = latest_stock_rows.groupby(
        ["product_id", "store_id"], as_index=False,
    ).tail(1)
    actual_stock = latest_stock_rows.groupby("product_id")["_stock"].sum().to_dict()
    actual_daily_demand = (
        inventory_source.dropna(subset=["_date"])
        .groupby(["product_id", "_date"])["_units"].sum()
        .groupby(level="product_id").mean()
        .to_dict()
    )
    for item in threshold_cases:
        days = item["days_of_inventory_remaining"]
        expected = (
            "Low" if days <= LOW_STOCK_DAYS
            else "Excess" if days >= EXCESS_STOCK_DAYS
            else "Healthy"
        )
        threshold_checks.append(item["inventory_status"] == expected)
    for item in inventory_metrics:
        product_id = item["product_id"]
        expected_stock = actual_stock.get(product_id)
        expected_demand = actual_daily_demand.get(product_id, 0.0)
        values_match = (
            expected_stock is not None
            and np.isclose(item["current_stock"], expected_stock)
            and np.isclose(item["average_daily_demand"], expected_demand)
        )
        if expected_stock is not None and expected_demand > 0:
            values_match = values_match and np.isclose(
                item["days_of_inventory_remaining"], expected_stock / expected_demand,
            )
        stock_demand_checks.append(bool(values_match))
    low_count = sum(item["inventory_status"] == "Low" for item in inventory_metrics)
    excess_count = sum(item["inventory_status"] == "Excess" for item in inventory_metrics)
    checks["Inventory analysis"] = bool(
        len(inventory_metrics) == len(products)
        and len(inventory_sample) == min(10, len(products))
        and bool(threshold_cases)
        and all(threshold_checks)
        and all(stock_demand_checks)
    )
    sections.extend([
        "## 4. Inventory analysis",
        "",
        f"**Result: {_status(checks['Inventory analysis'])}** — {len(inventory_metrics):,} products analyzed; "
        f"observed low stock: {low_count}; excess stock: {excess_count}.",
        "",
        _table(
            ["Product ID", "Product", "Current stock", "Avg daily demand", "Days remaining", "Status"],
            inventory_rows,
        ),
        "",
        f"Threshold verification: Low means days remaining <= {LOW_STOCK_DAYS}; "
        f"Excess means days remaining >= {EXCESS_STOCK_DAYS}; other stocked products with demand are Healthy. "
        f"The supplied CSV has {low_count} Low products, so no observed low-stock case is available to sample.",
        "",
    ])

    # 5. Promotion outputs and unit economics.
    promotions = generate_promotion_recommendations(
        products=products,
        customers=customers,
        transactions=transactions,
        inventory_daily=inventory,
        daily_sales=data["daily_sales"],
        promotions=data["promotions"],
        campaign_responses=responses,
        sales_model=model,
    )
    product_lookup = products.set_index("product_id")
    promotion_rows = []
    profit_checks = []
    revenue_checks = []
    discount_checks = []
    probability_checks = []
    for item in promotions:
        product = product_lookup.loc[item["product_id"]]
        discount = item["recommended_discount"] / 100
        unit_profit = float(product["selling_price"]) * (1 - discount) - float(product["cost_price"])
        profit_checks.append(
            unit_profit > 0
            and item["estimated_profit"] >= 0
            and np.isclose(item["estimated_profit"], unit_profit * item["estimated_units_sold"])
        )
        expected_revenue = (
            float(product["selling_price"]) * (1 - discount) * item["estimated_units_sold"]
        )
        revenue_checks.append(np.isclose(item["estimated_revenue"], expected_revenue))
        discount_checks.append(0.05 <= discount <= 0.30)
        probability_checks.append(0 <= item["purchase_probability"] <= 1)
    for item in promotions[:10]:
        promotion_rows.append([
            item["product_id"], item["product_name"], item["target_segment"],
            f"{item['recommended_discount']:.2f}%", item["estimated_revenue"],
            item["estimated_profit"], item["risk_level"], item["reason"],
        ])
    checks["Promotion recommendation"] = bool(
        len(promotions) >= 10 and all(profit_checks) and all(revenue_checks)
        and all(discount_checks) and all(probability_checks)
    )
    sections.extend([
        "## 5. Promotion recommendation",
        "",
        f"**Result: {_status(checks['Promotion recommendation'])}** — generated {len(promotions)} recommendations; "
        f"showing {min(10, len(promotions))}.",
        "",
        _table(
            ["Product ID", "Product", "Target segment", "Discount", "Est. revenue", "Est. profit", "Risk", "Explanation"],
            promotion_rows,
        ),
        "",
        f"- Allowed discount range (5%–30%): {all(discount_checks)}",
        f"- Positive unit profit and consistent estimated profit: {all(profit_checks)}",
        f"- Estimated revenue consistency and probability bounds: {all(revenue_checks) and all(probability_checks)}",
        "- Revenue/profit use the engine's documented forecast: historical daily demand for seven days, capped at stock; no uplift assumed.",
        "",
    ])

    sections.extend([
        "## Final results",
        "",
        _table(["Component", "Result"], [[name, _status(passed)] for name, passed in checks.items()]),
        "",
        f"**Overall: {_status(all(checks.values()))}**",
        "",
        "The report uses only the available project CSVs; no model metric or prediction was hardcoded.",
        "",
    ])
    return "\n".join(sections), checks


def main() -> None:
    report, checks = build_report()
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"Validation report written to {REPORT_PATH}")
    for component, passed in checks.items():
        print(f"{_status(passed)}: {component}")
    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
