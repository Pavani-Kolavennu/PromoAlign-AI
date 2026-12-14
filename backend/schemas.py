from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str
    application_name: str
    database_status: str


class DashboardSummaryResponse(BaseModel):
    kpis: dict[str, Any]
    sales_performance: list[dict[str, Any]]
    inventory_status: list[dict[str, Any]]
    category_performance: list[dict[str, Any]]
    recent_recommendations: list[dict[str, Any]]
    recent_campaigns: list[dict[str, Any]]


class ProductResponse(ORMResponse):
    product_id: str
    product_name: str
    category: str | None = None
    brand: str | None = None
    available_stock: float = 0
    reorder_point: float = 0
    stock_status: str = "Unknown"
    selling_price: float | None = None
    cost_price: float | None = None
    profit_margin: float | None = None


class InventoryResponse(BaseModel):
    product_id: str
    product_name: str
    current_stock: float | None = None
    reorder_point: float
    stock_status: str
    average_daily_demand: float
    days_remaining: float | None = None


class CustomerAnalyticsResponse(BaseModel):
    summary: dict[str, Any]
    segments: list[dict[str, Any]]
    purchase_behaviour: list[dict[str, Any]]
    preferred_categories: list[dict[str, Any]]


class CustomerRFMResponse(BaseModel):
    customer_id: str
    recency: int
    frequency: int
    monetary: float
    purchase_frequency: int
    preferred_categories: list[str]
    average_spending: float
    price_sensitivity: float | None = None
    segment: str


class RecommendationResponse(BaseModel):
    id: str
    product_id: str
    product_name: str
    product_category: str | None = None
    recommended_segment: str
    suggested_discount: float
    estimated_revenue: float
    estimated_profit: float
    purchase_probability: float
    predicted_daily_demand: float
    available_stock: float
    risk_level: str
    recommendation_score: float
    cross_sell_product_ids: list[str]
    assumptions: str
    reason: str
    status: str


class ProductRecommendationResponse(BaseModel):
    customer_id: str
    product_id: str
    product_name: str | None = None
    similarity_score: float
    recommendation_explanation: str


class PurchaseProbabilityResponse(BaseModel):
    customer_id: str
    product_id: str
    discount_percent: float
    purchase_probability: float


class SalesModelMetricsResponse(BaseModel):
    trained: bool
    training_rows: int
    train_rows: int
    test_rows: int
    split_strategy: str | None = None
    holdout_start_date: str | None = None
    train_class_counts: dict[str, int]
    test_class_counts: dict[str, int]
    metrics: dict[str, float | None]
    fallback_reason: str | None = None


class CampaignResponse(BaseModel):
    id: str
    promotion_id: str
    product_id: str
    product_name: str
    category: str | None = None
    discount_percentage: float | None = None
    start_date: date | None = None
    end_date: date | None = None
    promotion_type: str | None = None
    campaign_name: str
    target_segment: str | None = None
    expected_revenue: float | None = None
    expected_profit: float | None = None
    status: str