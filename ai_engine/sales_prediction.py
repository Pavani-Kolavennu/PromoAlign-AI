"""Leakage-aware purchase probability modeling from observed campaign exposures."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from .data_utils import load_datasets, json_value
except ImportError:  # Supports running this module directly from ai_engine.
    from data_utils import load_datasets, json_value

NUMERIC_FEATURES = [
    "price_sensitivity",
    "spending_index",
    "loyalty_score",
    "customer_purchase_count",
    "customer_avg_spend",
    "customer_recency_days",
    "customer_product_purchase_count",
    "product_price",
    "profit_margin_pct",
    "discount_pct",
    "preferred_category_match",
    "previous_customer_response_rate",
    "previous_pair_response_rate",
]
CATEGORICAL_FEATURES = ["age_group", "city", "preferred_category", "product_category", "brand", "promotion_type"]
FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def _number(frame: pd.DataFrame, column: str, default: float = 0) -> pd.Series:
    if column not in frame:
        return pd.Series(default, index=frame.index, dtype=float)
    return pd.to_numeric(frame[column], errors="coerce")


def _make_exposure_features(
    customers: pd.DataFrame,
    products: pd.DataFrame,
    promotions: pd.DataFrame,
    transactions: pd.DataFrame,
    responses: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    required = {"customer_id", "product_id", "converted"}
    if not required.issubset(responses.columns):
        return pd.DataFrame(columns=FEATURE_COLUMNS), pd.Series(dtype=int)
    if "customer_id" not in customers:
        customers = pd.DataFrame(columns=["customer_id"])
    if "product_id" not in products:
        products = pd.DataFrame(columns=["product_id"])
    exposures = responses.copy()
    exposures["_row_order"] = np.arange(len(exposures))
    exposures["_date"] = pd.to_datetime(exposures.get("exposure_date"), errors="coerce")
    exposures["customer_id"] = exposures["customer_id"].astype(str)
    exposures["product_id"] = exposures["product_id"].astype(str)

    customer_cols = [name for name in ("customer_id", "age_group", "city", "preferred_category",
                                        "price_sensitivity", "spending_index", "loyalty_score") if name in customers]
    product_cols = [name for name in ("product_id", "category", "brand", "selling_price", "profit_margin_pct")
                    if name in products]
    exposures = exposures.merge(customers[customer_cols].drop_duplicates("customer_id"),
                                on="customer_id", how="left")
    exposures = exposures.merge(products[product_cols].drop_duplicates("product_id"),
                                on="product_id", how="left")
    if "promotion_id" in exposures and "promotion_id" in promotions:
        promo_cols = [name for name in ("promotion_id", "discount_pct", "promotion_type") if name in promotions]
        exposures = exposures.merge(promotions[promo_cols].drop_duplicates("promotion_id"),
                                    on="promotion_id", how="left", suffixes=("", "_promotion"))
        if "discount_pct" not in exposures and "discount_pct_promotion" in exposures:
            exposures["discount_pct"] = exposures["discount_pct_promotion"]
        if "promotion_type" not in exposures and "promotion_type_promotion" in exposures:
            exposures["promotion_type"] = exposures["promotion_type_promotion"]

    # Build strictly pre-exposure transaction aggregates with sorted per-customer histories.
    tx = transactions.copy()
    histories: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray]]] = {}
    if {"customer_id", "transaction_datetime"}.issubset(tx.columns):
        tx["customer_id"] = tx["customer_id"].astype(str)
        tx["_date"] = pd.to_datetime(tx["transaction_datetime"], errors="coerce")
        tx["_revenue"] = _number(tx, "line_revenue", np.nan)
        if "line_revenue" not in tx:
            tx["_revenue"] = _number(tx, "quantity") * _number(tx, "unit_price")
        tx["_quantity"] = _number(tx, "quantity", 1).fillna(1)
        tx = tx.dropna(subset=["_date"]).sort_values("_date")
        for customer_id, rows in tx.groupby("customer_id", sort=False):
            dates = rows["_date"].astype("int64").to_numpy()
            revenue = rows["_revenue"].fillna(0).to_numpy(dtype=float)
            quantity = rows["_quantity"].fillna(0).to_numpy(dtype=float)
            pair_dates = {
                str(product_id): group["_date"].astype("int64").to_numpy()
                for product_id, group in rows.groupby("product_id")
            } if "product_id" in rows else {}
            histories[str(customer_id)] = (
                dates,
                np.concatenate(([0.0], np.cumsum(revenue))),
                np.concatenate(([0.0], np.cumsum(quantity))),
                pair_dates,
            )

    exposures = exposures.sort_values(["_date", "_row_order"], na_position="last")
    customer_counts: list[int] = []
    customer_spends: list[float] = []
    recencies: list[float] = []
    pair_counts: list[int] = []
    prior_customer: dict[str, list[int]] = {}
    prior_pair: dict[tuple[str, str], list[int]] = {}
    customer_response_rates: list[float] = []
    pair_response_rates: list[float] = []
    for _, date_rows in exposures.groupby("_date", sort=False, dropna=False):
        date_updates: list[tuple[str, str, int]] = []
        for _, row in date_rows.iterrows():
            cid, pid = str(row["customer_id"]), str(row["product_id"])
            date = row["_date"]
            hist = histories.get(cid)
            count, spend, recency, pair_count = 0, 0.0, np.nan, 0
            if hist is not None and pd.notna(date):
                dates, revenue_prefix, quantity_prefix, pair_dates = hist
                cutoff = int(pd.Timestamp(date).value)
                idx = int(np.searchsorted(dates, cutoff, side="left"))
                count = idx
                spend = float(revenue_prefix[idx] / idx) if idx else 0.0
                recency = float((cutoff - int(dates[idx - 1])) / 86_400_000_000_000) if idx else np.nan
                pair_count = int(np.searchsorted(pair_dates.get(pid, np.array([], dtype=np.int64)), cutoff, side="left"))
            customer_counts.append(count)
            customer_spends.append(spend)
            recencies.append(recency)
            pair_counts.append(pair_count)

            customer_history = prior_customer.get(cid, [0, 0])
            pair_history = prior_pair.get((cid, pid), [0, 0])
            customer_response_rates.append(customer_history[1] / customer_history[0] if customer_history[0] else 0.0)
            pair_response_rates.append(pair_history[1] / pair_history[0] if pair_history[0] else 0.0)
            label = int(pd.to_numeric(pd.Series([row["converted"]]), errors="coerce").fillna(0).iloc[0])
            date_updates.append((cid, pid, label))
        # Exposure outcomes from a date are not treated as known for other exposures that day.
        for cid, pid, label in date_updates:
            customer_history = prior_customer.get(cid, [0, 0])
            pair_history = prior_pair.get((cid, pid), [0, 0])
            prior_customer[cid] = [customer_history[0] + 1, customer_history[1] + label]
            prior_pair[(cid, pid)] = [pair_history[0] + 1, pair_history[1] + label]

    exposures["customer_purchase_count"] = customer_counts
    exposures["customer_avg_spend"] = customer_spends
    exposures["customer_recency_days"] = recencies
    exposures["customer_product_purchase_count"] = pair_counts
    exposures["previous_customer_response_rate"] = customer_response_rates
    exposures["previous_pair_response_rate"] = pair_response_rates
    exposures["preferred_category_match"] = (
        exposures.get("preferred_category", pd.Series("", index=exposures.index)).fillna("").astype(str)
        == exposures.get("category", pd.Series("", index=exposures.index)).fillna("").astype(str)
    ).astype(float)
    mappings = {
        "price_sensitivity": "price_sensitivity",
        "spending_index": "spending_index",
        "loyalty_score": "loyalty_score",
        "product_price": "selling_price",
        "profit_margin_pct": "profit_margin_pct",
        "discount_pct": "discount_pct",
    }
    for feature, source in mappings.items():
        exposures[feature] = _number(exposures, source)
    for feature, source in {
        "product_category": "category",
        "age_group": "age_group",
        "city": "city",
        "preferred_category": "preferred_category",
        "brand": "brand",
        "promotion_type": "promotion_type",
    }.items():
        exposures[feature] = exposures[source] if source in exposures else ""

    targets = pd.to_numeric(exposures["converted"], errors="coerce")
    valid = targets.isin([0, 1])
    return exposures.loc[valid, FEATURE_COLUMNS].reset_index(drop=True), targets.loc[valid].astype(int).reset_index(drop=True)


def _build_pipeline() -> Pipeline:
    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", Pipeline([
                ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                ("scale", StandardScaler()),
            ]), NUMERIC_FEATURES),
            ("categorical", Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
                ("onehot", OneHotEncoder(handle_unknown="ignore")),
            ]), CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
    return Pipeline([
        ("preprocess", preprocess),
        ("classifier", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
    ])


def _ordered_response_rows(responses: pd.DataFrame) -> pd.DataFrame:
    """Return valid campaign labels in the same chronological order as engineered features."""
    required = {"customer_id", "product_id", "exposure_date", "converted"}
    if not required.issubset(responses.columns):
        return pd.DataFrame(columns=["customer_id", "product_id", "_date", "_target"])
    rows = responses[["customer_id", "product_id", "exposure_date", "converted"]].copy()
    rows["_row_order"] = np.arange(len(rows))
    rows["_date"] = pd.to_datetime(rows["exposure_date"], errors="coerce")
    rows["_target"] = pd.to_numeric(rows["converted"], errors="coerce")
    rows = rows[rows["_target"].isin([0, 1])]
    rows["customer_id"] = rows["customer_id"].astype(str)
    rows["product_id"] = rows["product_id"].astype(str)
    return rows.sort_values(["_date", "_row_order"], na_position="last").reset_index(drop=True)


def _response_history_features(
    samples: pd.DataFrame,
    history: pd.DataFrame,
) -> tuple[list[float], list[float]]:
    """Calculate lagged response rates using only the supplied earlier history."""
    customer_history: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    pair_history: dict[tuple[str, str], tuple[np.ndarray, np.ndarray]] = {}
    for customer_id, rows in history.groupby("customer_id", sort=False):
        dates = rows["_date"].astype("int64").to_numpy()
        labels = rows["_target"].to_numpy(dtype=float)
        customer_history[str(customer_id)] = (
            dates,
            np.concatenate(([0.0], np.cumsum(labels))),
        )
        for product_id, pair_rows in rows.groupby("product_id", sort=False):
            pair_dates = pair_rows["_date"].astype("int64").to_numpy()
            pair_labels = pair_rows["_target"].to_numpy(dtype=float)
            pair_history[(str(customer_id), str(product_id))] = (
                pair_dates,
                np.concatenate(([0.0], np.cumsum(pair_labels))),
            )

    customer_rates: list[float] = []
    pair_rates: list[float] = []
    for _, sample in samples.iterrows():
        cutoff = int(pd.Timestamp(sample["_date"]).value)
        customer_id, product_id = str(sample["customer_id"]), str(sample["product_id"])
        dates, prefix = customer_history.get(
            customer_id, (np.array([], dtype=np.int64), np.array([0.0])),
        )
        count = int(np.searchsorted(dates, cutoff, side="left"))
        customer_rates.append(float(prefix[count] / count) if count else 0.0)
        dates, prefix = pair_history.get(
            (customer_id, product_id), (np.array([], dtype=np.int64), np.array([0.0])),
        )
        count = int(np.searchsorted(dates, cutoff, side="left"))
        pair_rates.append(float(prefix[count] / count) if count else 0.0)
    return customer_rates, pair_rates


@dataclass
class SalesPredictionModel:
    """Fitted model and transparent rule fallback for purchase probability."""

    pipeline: Pipeline | None
    customers: pd.DataFrame
    products: pd.DataFrame
    transactions: pd.DataFrame
    campaign_responses: pd.DataFrame
    trained: bool
    metrics: dict[str, float | None]
    training_rows: int
    fallback_reason: str | None = None
    train_rows: int = 0
    test_rows: int = 0
    split_strategy: str | None = None
    holdout_start_date: str | None = None
    train_class_counts: dict[str, int] = field(default_factory=dict)
    test_class_counts: dict[str, int] = field(default_factory=dict)
    _customer_transactions: dict[str, pd.DataFrame] = field(default_factory=dict, repr=False)
    _pair_purchase_counts: dict[tuple[str, str], int] = field(default_factory=dict, repr=False)
    _customer_profiles: dict[str, dict[str, Any]] = field(default_factory=dict, repr=False)
    _product_profiles: dict[str, dict[str, Any]] = field(default_factory=dict, repr=False)
    _customer_response_rates: dict[str, float] = field(default_factory=dict, repr=False)
    _pair_response_rates: dict[tuple[str, str], float] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if "customer_id" in self.customers:
            self._customer_profiles = {
                str(row["customer_id"]): row
                for row in self.customers.to_dict(orient="records")
            }
        if "product_id" in self.products:
            self._product_profiles = {
                str(row["product_id"]): row
                for row in self.products.to_dict(orient="records")
            }
        if "customer_id" in self.transactions:
            tx = self.transactions.copy()
            tx["customer_id"] = tx["customer_id"].astype(str)
            self._customer_transactions = {
                str(customer_id): rows for customer_id, rows in tx.groupby("customer_id", sort=False)
            }
            if "product_id" in tx:
                pairs = tx.assign(product_id=tx["product_id"].astype(str)).groupby(
                    ["customer_id", "product_id"]
                ).size()
                self._pair_purchase_counts = {
                    (str(customer_id), str(product_id)): int(count)
                    for (customer_id, product_id), count in pairs.items()
                }
        if {"customer_id", "converted"}.issubset(self.campaign_responses.columns):
            responses = self.campaign_responses.copy()
            responses["customer_id"] = responses["customer_id"].astype(str)
            responses["_converted"] = pd.to_numeric(responses["converted"], errors="coerce")
            self._customer_response_rates = responses.groupby("customer_id")["_converted"].mean().to_dict()
            if "product_id" in responses:
                responses["product_id"] = responses["product_id"].astype(str)
                self._pair_response_rates = responses.groupby(
                    ["customer_id", "product_id"]
                )["_converted"].mean().to_dict()

    def _feature_rows(self, customer_id: str, product_id: str, discount: float) -> pd.DataFrame:
        customer = self._customer_profiles.get(str(customer_id), {})
        product = self._product_profiles.get(str(product_id), {})
        tx = self.transactions
        customer_tx = self._customer_transactions.get(str(customer_id), pd.DataFrame())
        pair_count = self._pair_purchase_counts.get((str(customer_id), str(product_id)), 0)
        amounts = _number(customer_tx, "line_revenue") if "line_revenue" in customer_tx else (
            _number(customer_tx, "quantity") * _number(customer_tx, "unit_price")
        )
        dates = (
            pd.to_datetime(customer_tx["transaction_datetime"], errors="coerce").dropna()
            if "transaction_datetime" in customer_tx else pd.Series(dtype="datetime64[ns]")
        )
        recency = (
            (pd.to_datetime(tx["transaction_datetime"], errors="coerce").max().normalize()
             - dates.max().normalize()).days
            if not dates.empty and "transaction_datetime" in tx else np.nan
        )
        customer_response_rate = self._customer_response_rates.get(str(customer_id), 0.0)
        pair_response_rate = self._pair_response_rates.get((str(customer_id), str(product_id)), 0.0)
        preferred = str(customer.get("preferred_category", ""))
        category = str(product.get("category", ""))
        row = {
            "price_sensitivity": customer.get("price_sensitivity"),
            "spending_index": customer.get("spending_index"),
            "loyalty_score": customer.get("loyalty_score"),
            "customer_purchase_count": len(customer_tx),
            "customer_avg_spend": float(amounts.mean()) if not amounts.empty else np.nan,
            "customer_recency_days": recency,
            "customer_product_purchase_count": pair_count,
            "product_price": product.get("selling_price"),
            "profit_margin_pct": product.get("profit_margin_pct"),
            "discount_pct": discount,
            "preferred_category_match": float(bool(category) and preferred == category),
            "previous_customer_response_rate": customer_response_rate if pd.notna(customer_response_rate) else 0.0,
            "previous_pair_response_rate": pair_response_rate if pd.notna(pair_response_rate) else 0.0,
            "age_group": customer.get("age_group", ""),
            "city": customer.get("city", ""),
            "preferred_category": preferred,
            "product_category": category,
            "brand": product.get("brand", ""),
            "promotion_type": "",
        }
        return pd.DataFrame([row], columns=FEATURE_COLUMNS)

    def predict_probability(self, customer_id: str, product_id: str, discount: float = 0.0) -> float:
        """Return P(purchase) in [0, 1], using the trained model or explicit fallback."""
        features = self._feature_rows(customer_id, product_id, discount)
        if self.trained and self.pipeline is not None:
            return float(np.clip(self.pipeline.predict_proba(features)[0, 1], 0, 1))
        customer_row = pd.Series(self._customer_profiles.get(str(customer_id), {}), dtype=object)
        product_row = pd.Series(self._product_profiles.get(str(product_id), {}), dtype=object)
        category_match = float(
            pd.notna(customer_row.get("preferred_category"))
            and customer_row.get("preferred_category") == product_row.get("category")
        )
        sensitivity = pd.to_numeric(pd.Series([customer_row.get("price_sensitivity")]), errors="coerce").iloc[0]
        price_signal = 0.5 if pd.isna(sensitivity) else 1 - float(sensitivity) + min(max(discount, 0), 0.3)
        loyalty = pd.to_numeric(pd.Series([customer_row.get("loyalty_score")]), errors="coerce").iloc[0]
        loyalty_signal = 0.5 if pd.isna(loyalty) else float(loyalty)
        history_signal = min(1.0, float(features.iloc[0]["customer_product_purchase_count"]) / 3)
        return float(np.clip(0.05 + 0.35 * category_match + 0.25 * price_signal + 0.2 * loyalty_signal
                             + 0.15 * history_signal, 0.01, 0.95))


def train_sales_model(
    customers: pd.DataFrame | None = None,
    products: pd.DataFrame | None = None,
    transactions: pd.DataFrame | None = None,
    promotions: pd.DataFrame | None = None,
    campaign_responses: pd.DataFrame | None = None,
    data_dir: str | None = None,
) -> SalesPredictionModel:
    """Train and evaluate on campaign exposures; only pre-exposure data enters features."""
    data = (
        {}
        if all(value is not None for value in (
            customers, products, transactions, promotions, campaign_responses,
        ))
        else load_datasets(data_dir)
    )
    customers = customers.copy() if customers is not None else data["customers"].copy()
    products = products.copy() if products is not None else data["products"].copy()
    transactions = transactions.copy() if transactions is not None else data["transactions"].copy()
    promotions = promotions.copy() if promotions is not None else data["promotions"].copy()
    responses = campaign_responses.copy() if campaign_responses is not None else data["campaign_responses"].copy()
    for frame, key in ((customers, "customer_id"), (products, "product_id"), (transactions, "customer_id")):
        if key in frame:
            frame[key] = frame[key].astype(str)
    features, target = _make_exposure_features(customers, products, promotions, transactions, responses)
    ordered_responses = _ordered_response_rows(responses)
    if len(features) != len(ordered_responses):
        features = features.iloc[:0].copy()
        target = target.iloc[:0].copy()
        ordered_responses = ordered_responses.iloc[:0].copy()
    dated = ordered_responses["_date"].notna()
    features = features.loc[dated.to_numpy()].reset_index(drop=True)
    target = target.loc[dated.to_numpy()].reset_index(drop=True)
    ordered_responses = ordered_responses.loc[dated].reset_index(drop=True)
    model = SalesPredictionModel(
        None, customers, products, transactions, responses, False, {}, len(target),
    )
    counts = target.value_counts()
    if len(target) < 30 or len(counts) != 2 or counts.min() < 2:
        model.fallback_reason = "Insufficient observed positive/negative campaign exposures to train reliably."
        return model

    dates = ordered_responses["_date"].drop_duplicates().sort_values().to_list()
    if len(dates) < 2:
        model.fallback_reason = "At least two exposure dates are required for a chronological holdout."
        return model
    boundary_index = min(len(dates) - 1, max(1, int(len(dates) * 0.8)))
    holdout_start = dates[boundary_index]
    train_mask = ordered_responses["_date"] < holdout_start
    test_mask = ~train_mask
    train_indices = np.flatnonzero(train_mask.to_numpy())
    test_indices = np.flatnonzero(test_mask.to_numpy())
    x_train, x_test = features.iloc[train_indices].copy(), features.iloc[test_indices].copy()
    y_train, y_test = target.iloc[train_indices], target.iloc[test_indices]
    if y_train.nunique() != 2 or len(y_test) == 0:
        model.fallback_reason = "Chronological split lacks both training classes or a non-empty holdout."
        return model

    # Holdout lag features may use training-period outcomes only, never holdout labels.
    history = ordered_responses.iloc[train_indices]
    test_rows = ordered_responses.iloc[test_indices]
    customer_rates, pair_rates = _response_history_features(test_rows, history)
    x_test["previous_customer_response_rate"] = customer_rates
    x_test["previous_pair_response_rate"] = pair_rates
    model.train_rows = len(train_indices)
    model.test_rows = len(test_indices)
    model.split_strategy = "chronological_by_exposure_date"
    model.holdout_start_date = holdout_start.date().isoformat()
    model.train_class_counts = {
        str(int(label)): int(count) for label, count in y_train.value_counts().items()
    }
    model.test_class_counts = {
        str(int(label)): int(count) for label, count in y_test.value_counts().items()
    }

    evaluation_pipeline = _build_pipeline()
    evaluation_pipeline.fit(x_train, y_train)
    probabilities = evaluation_pipeline.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    metrics: dict[str, float | None] = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
        "f1": float(f1_score(y_test, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, probabilities)) if y_test.nunique() == 2 else None,
    }
    model.pipeline = _build_pipeline().fit(features, target)
    model.trained = True
    model.metrics = json_value(metrics)
    return model


def predict_purchase_probability(
    customer_id: str,
    product_id: str,
    discount: float = 0.0,
    model: SalesPredictionModel | None = None,
    data_dir: str | None = None,
) -> float:
    """Convenience function to predict a single customer/product pair."""
    predictor = model or train_sales_model(data_dir=data_dir)
    return predictor.predict_probability(customer_id, product_id, discount)
