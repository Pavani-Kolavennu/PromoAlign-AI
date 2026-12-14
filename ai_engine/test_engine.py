"""Focused tests for dataset loading and end-to-end recommendation behavior."""

from __future__ import annotations

import unittest

import pandas as pd

from ai_engine.customer_analysis import analyze_customers
from ai_engine.data_utils import is_json_serializable, load_datasets
from ai_engine.inventory_analysis import analyze_inventory
from ai_engine.product_recommendation import recommend_products
from ai_engine.recommendation import generate_promotion_recommendations
from ai_engine.sales_prediction import _make_exposure_features, train_sales_model


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_datasets()
        cls.model = train_sales_model(
            cls.data["customers"],
            cls.data["products"],
            cls.data["transactions"],
            cls.data["promotions"],
            cls.data["campaign_responses"],
        )

    def test_csv_loading_and_observed_dataset_relationships(self) -> None:
        expected = {
            "customers", "products", "transactions", "daily_sales",
            "inventory_daily", "promotions", "campaign_responses",
        }
        self.assertEqual(set(self.data), expected)
        for name in expected:
            self.assertFalse(self.data[name].empty, f"{name}.csv should be discoverable")
        self.assertTrue(set(self.data["transactions"]["customer_id"]).issubset(
            set(self.data["customers"]["customer_id"])
        ))
        self.assertTrue(set(self.data["transactions"]["product_id"]).issubset(
            set(self.data["products"]["product_id"])
        ))

    def test_customer_rfm_and_segmentation_are_json_compatible(self) -> None:
        results = analyze_customers(
            self.data["customers"], self.data["transactions"], self.data["products"]
        )
        self.assertEqual(len(results), len(self.data["customers"]))
        self.assertTrue({"Premium", "Budget", "Loyal", "Occasional", "At Risk"}.intersection(
            {item["segment"] for item in results}
        ))
        self.assertTrue(is_json_serializable(results))
        self.assertGreaterEqual(results[0]["recency"], 0)
        self.assertGreaterEqual(results[0]["frequency"], 0)

    def test_inventory_analysis_calculates_stock_and_demand(self) -> None:
        results = analyze_inventory(
            self.data["products"], self.data["inventory_daily"], self.data["daily_sales"]
        )
        self.assertEqual(len(results), len(self.data["products"]))
        self.assertTrue(any(item["average_daily_demand"] > 0 for item in results))
        self.assertTrue(all(0 <= item["inventory_pressure_score"] <= 100 for item in results))
        self.assertTrue(is_json_serializable(results))

    def test_logistic_regression_trains_on_observed_negatives(self) -> None:
        model = self.model
        self.assertTrue(model.trained, model.fallback_reason)
        self.assertGreater(model.training_rows, 0)
        self.assertEqual(model.train_rows + model.test_rows, model.training_rows)
        self.assertEqual(model.split_strategy, "chronological_by_exposure_date")
        self.assertIsNotNone(model.holdout_start_date)
        self.assertEqual(set(model.train_class_counts), {"0", "1"})
        self.assertEqual(set(model.test_class_counts), {"0", "1"})
        for metric in ("accuracy", "precision", "recall", "f1", "roc_auc"):
            self.assertIn(metric, model.metrics)
            self.assertIsNotNone(model.metrics[metric])
            self.assertTrue(0 <= model.metrics[metric] <= 1)
        probability = model.predict_probability("C00001", "P0001", 0.1)
        self.assertTrue(0 <= probability <= 1)

    def test_insufficient_model_data_uses_explicit_fallback(self) -> None:
        customers = pd.DataFrame([{
            "customer_id": "C1", "preferred_category": "Food", "price_sensitivity": 0.5,
        }])
        products = pd.DataFrame([{
            "product_id": "P1", "category": "Food", "selling_price": 10, "cost_price": 4,
        }])
        responses = pd.DataFrame({
            "customer_id": ["C1", "C1", "C1"],
            "product_id": ["P1", "P1", "P1"],
            "exposure_date": ["2025-01-01", "2025-01-02", "2025-01-03"],
            "converted": [1, 1, 1],
        })
        model = train_sales_model(
            customers=customers,
            products=products,
            transactions=pd.DataFrame(),
            promotions=pd.DataFrame(),
            campaign_responses=responses,
        )
        self.assertFalse(model.trained)
        self.assertIn("Insufficient", model.fallback_reason)
        self.assertTrue(0 <= model.predict_probability("C1", "P1", 0.1) <= 1)

    def test_same_day_response_outcomes_do_not_leak_into_features(self) -> None:
        customers = pd.DataFrame([{"customer_id": "C1", "preferred_category": "Food"}])
        products = pd.DataFrame([{
            "product_id": "P1", "category": "Food", "selling_price": 10,
        }])
        exposures = pd.DataFrame({
            "customer_id": ["C1", "C1"],
            "product_id": ["P1", "P1"],
            "exposure_date": ["2025-01-01", "2025-01-01"],
            "converted": [1, 0],
        })
        features, _ = _make_exposure_features(
            customers, products, pd.DataFrame(), pd.DataFrame(), exposures,
        )
        self.assertEqual(features["previous_customer_response_rate"].tolist(), [0.0, 0.0])
        self.assertEqual(features["previous_pair_response_rate"].tolist(), [0.0, 0.0])

    def test_content_recommendations_and_exclusions(self) -> None:
        customer_id = str(self.data["customers"].iloc[0]["customer_id"])
        purchased = set(self.data["transactions"].loc[
            self.data["transactions"]["customer_id"].astype(str) == customer_id, "product_id"
        ].astype(str))
        recommendations = recommend_products(
            customer_id,
            self.data["customers"],
            self.data["products"],
            self.data["transactions"],
            self.data["inventory_daily"],
            top_n=5,
        )
        self.assertTrue(recommendations)
        self.assertLessEqual(len(recommendations), 5)
        self.assertTrue(all(item["product_id"] not in purchased for item in recommendations))
        self.assertTrue(all(0 <= item["similarity_score"] <= 1 for item in recommendations))
        self.assertTrue(all(item["recommendation_explanation"] for item in recommendations))
        self.assertTrue(is_json_serializable(recommendations))

    def test_promotion_recommendations_keep_positive_margin_and_valid_discounts(self) -> None:
        recommendations = generate_promotion_recommendations(
            products=self.data["products"],
            customers=self.data["customers"],
            transactions=self.data["transactions"],
            inventory_daily=self.data["inventory_daily"],
            daily_sales=self.data["daily_sales"],
            promotions=self.data["promotions"],
            campaign_responses=self.data["campaign_responses"],
            sales_model=self.model,
        )
        self.assertTrue(recommendations)
        self.assertGreaterEqual(len(recommendations), 10)
        self.assertTrue(is_json_serializable(recommendations))
        products = self.data["products"].set_index("product_id")
        for item in recommendations:
            product = products.loc[item["product_id"]]
            discount = item["recommended_discount"] / 100
            unit_profit = product["selling_price"] * (1 - discount) - product["cost_price"]
            self.assertGreaterEqual(discount, 0.05)
            self.assertLessEqual(discount, 0.30)
            self.assertGreater(unit_profit, 0)
            self.assertAlmostEqual(item["estimated_profit"], unit_profit * item["estimated_units_sold"])


if __name__ == "__main__":
    unittest.main()
