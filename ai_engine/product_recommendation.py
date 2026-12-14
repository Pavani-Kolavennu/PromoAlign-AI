"""Content-based product discovery and cross-sell recommendations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

try:
    from .data_utils import load_datasets, json_value
except ImportError:  # Supports running this module directly from ai_engine.
    from data_utils import load_datasets, json_value


def recommend_products(
    customer_id: str,
    customers: pd.DataFrame | None = None,
    products: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    inventory: pd.DataFrame | None = None,
    top_n: int = 5,
    exclude_purchased: bool = True,
    data_dir: str | None = None,
) -> list[dict[str, Any]]:
    """Recommend in-stock, positive-margin products with explainable similarity."""
    if all(value is not None for value in (customers, products, transactions, inventory)):
        data = {}
    else:
        data = load_datasets(data_dir)
    customers = customers.copy() if customers is not None else data["customers"].copy()
    products = products.copy() if products is not None else data["products"].copy()
    transactions = transactions.copy() if transactions is not None else data["transactions"].copy()
    inventory = inventory.copy() if inventory is not None else data["inventory_daily"].copy()
    if "product_id" not in products or products.empty or top_n <= 0:
        return []
    products["product_id"] = products["product_id"].astype(str)
    customer_rows = customers[
        customers.get("customer_id", pd.Series(dtype=str)).astype(str) == str(customer_id)
    ]
    customer = customer_rows.iloc[0].to_dict() if not customer_rows.empty else {}
    customer_tx = transactions[
        transactions.get("customer_id", pd.Series(dtype=str)).astype(str) == str(customer_id)
    ].copy()
    purchased_ids = set(customer_tx.get("product_id", pd.Series(dtype=str)).astype(str))

    available: dict[str, float] = {}
    if {"product_id", "date", "closing_stock"}.issubset(inventory.columns):
        inventory["product_id"] = inventory["product_id"].astype(str)
        inventory["_date"] = pd.to_datetime(inventory["date"], errors="coerce")
        inventory["_stock"] = pd.to_numeric(inventory["closing_stock"], errors="coerce")
        valid = inventory.dropna(subset=["_date", "_stock"])
        if "store_id" in valid:
            latest = valid.sort_values("_date").groupby(["product_id", "store_id"], as_index=False).tail(1)
        else:
            latest = valid.sort_values("_date").groupby("product_id", as_index=False).tail(1)
        available = latest.groupby("product_id")["_stock"].sum().to_dict()

    cost = pd.to_numeric(products["cost_price"], errors="coerce") if "cost_price" in products else pd.Series(np.nan, index=products.index)
    price = pd.to_numeric(products["selling_price"], errors="coerce") if "selling_price" in products else pd.Series(np.nan, index=products.index)
    products["_margin"] = (price - cost) / price.replace(0, np.nan)

    # Use any available descriptive text; category/brand/seasonality form the fallback corpus.
    text_columns = [
        column for column in ("product_name", "category", "brand", "seasonality", "description")
        if column in products.columns
    ]
    corpus = products[text_columns].fillna("").astype(str).agg(" ".join, axis=1)
    try:
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(corpus)
        product_position = {pid: index for index, pid in enumerate(products["product_id"])}
        history_positions = [product_position[pid] for pid in purchased_ids if pid in product_position]
        history_similarity = (
            cosine_similarity(matrix, matrix[history_positions]).mean(axis=1)
            if history_positions else np.zeros(len(products))
        )
    except ValueError:
        history_similarity = np.zeros(len(products))

    preferred = str(customer.get("preferred_category", ""))
    category_match = products.get("category", pd.Series("", index=products.index)).fillna("").astype(str).eq(preferred)
    if not customer_tx.empty and {"product_id", "quantity"}.issubset(customer_tx.columns):
        quantities = pd.to_numeric(customer_tx["quantity"], errors="coerce").fillna(1)
        customer_tx = customer_tx.assign(_quantity=quantities)
        bought = customer_tx.groupby("product_id")["_quantity"].sum()
        customer_tx = customer_tx.merge(
            products[["product_id"] + (["category"] if "category" in products else [])],
            on="product_id", how="left",
        )
        category_weights = customer_tx.groupby("category")["_quantity"].sum() if "category" in customer_tx else pd.Series(dtype=float)
        if not category_weights.empty:
            normalized = category_weights / category_weights.max()
            category_match = products.get("category", pd.Series("", index=products.index)).map(normalized).fillna(0).clip(0, 1)
        purchase_weights = bought.to_dict()
    else:
        purchase_weights = {}

    historical_prices = (
        pd.to_numeric(customer_tx["unit_price"], errors="coerce").dropna()
        if "unit_price" in customer_tx else pd.Series(dtype=float)
    )
    typical_price = float(historical_prices.median()) if not historical_prices.empty else np.nan
    product_prices = pd.to_numeric(products["selling_price"], errors="coerce") if "selling_price" in products else pd.Series(np.nan, index=products.index)
    if pd.notna(typical_price) and typical_price > 0:
        price_similarity = (1 - (np.log1p(product_prices.clip(lower=0)) - np.log1p(typical_price)).abs() / 4).clip(0, 1)
    else:
        price_similarity = pd.Series(0.5, index=products.index)
    purchase_similarity = products["product_id"].map(purchase_weights).fillna(0)
    if not purchase_similarity.empty and purchase_similarity.max() > 0:
        purchase_similarity = (purchase_similarity / purchase_similarity.max()).clip(0, 1)
    scores = 0.4 * np.asarray(history_similarity) + 0.35 * category_match.to_numpy(dtype=float) \
        + 0.15 * price_similarity.fillna(0).to_numpy(dtype=float) + 0.1 * purchase_similarity.to_numpy(dtype=float)

    output = []
    for index, product in products.iterrows():
        product_id = str(product["product_id"])
        selling_price = pd.to_numeric(pd.Series([product.get("selling_price")]), errors="coerce").iloc[0]
        cost_price = pd.to_numeric(pd.Series([product.get("cost_price")]), errors="coerce").iloc[0]
        if product_id in purchased_ids and exclude_purchased:
            continue
        if available and available.get(product_id, 0) <= 0:
            continue
        if (
            pd.isna(selling_price) or pd.isna(cost_price) or selling_price <= 0
            or selling_price * 0.95 - cost_price <= 0
        ):
            continue
        score = float(np.clip(scores[products.index.get_loc(index)], 0, 1))
        reasons = []
        if bool(category_match.loc[index]):
            reasons.append(f"matches the customer's {preferred or 'preferred'} category")
        if history_similarity[products.index.get_loc(index)] > 0:
            reasons.append("is similar to previously purchased products")
        if pd.notna(typical_price) and typical_price > 0 and price_similarity.loc[index] >= 0.7:
            reasons.append("fits the customer's typical price range")
        if not reasons:
            reasons.append("offers a positive-margin product discovery option")
        output.append({
            "customer_id": str(customer_id),
            "product_id": product_id,
            "product_name": product.get("product_name"),
            "similarity_score": score,
            "recommendation_explanation": "; ".join(reasons),
        })
    output.sort(key=lambda item: (-item["similarity_score"], item["product_id"]))
    return [json_value(item) for item in output[:top_n]]
