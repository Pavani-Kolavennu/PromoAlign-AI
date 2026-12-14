"""PromoAlign-AI explainable recommendation engine."""

from .customer_analysis import analyze_customer, analyze_customers
from .inventory_analysis import analyze_inventory, analyze_inventory_for_product
from .product_recommendation import recommend_products
from .recommendation import generate_promotion_recommendations, recommend_promotions
from .sales_prediction import SalesPredictionModel, predict_purchase_probability, train_sales_model

__all__ = [
    "SalesPredictionModel",
    "analyze_customer",
    "analyze_customers",
    "analyze_inventory",
    "analyze_inventory_for_product",
    "generate_promotion_recommendations",
    "predict_purchase_probability",
    "recommend_products",
    "recommend_promotions",
    "train_sales_model",
]
