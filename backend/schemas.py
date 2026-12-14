from datetime import date

from pydantic import BaseModel, ConfigDict


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    status: str
    application_name: str
    database_status: str


class DashboardSummaryResponse(BaseModel):
    total_customers: int
    total_products: int
    total_sales_revenue: float
    total_inventory_units: int
    low_stock_product_count: int
    excess_stock_product_count: int
    total_campaigns: int


class ProductResponse(ORMResponse):
    product_id: str
    product_name: str
    category: str | None = None
    selling_price: float | None = None
    cost_price: float | None = None
    profit_margin: float | None = None


class InventoryResponse(ORMResponse):
    inventory_id: int
    product_id: str
    product_name: str
    store: str
    stock_quantity: int
    reorder_level: int | None = None
    stock_status: str


class CustomerResponse(ORMResponse):
    customer_id: str
    age: str | None = None
    gender: str | None = None
    city: str | None = None
    customer_segment: str | None = None
    preferred_category: str | None = None
    average_order_value: float | None = None


class RecommendationResponse(BaseModel):
    product_id: str
    product_name: str
    category: str | None = None
    current_stock: int
    demand_level: str
    recommended_discount: float
    target_customer_segment: str
    estimated_revenue: float
    estimated_profit: float
    recommendation_reason: str
    risk_level: str


class CampaignResponse(ORMResponse):
    promotion_id: str
    product_id: str
    product_name: str
    category: str | None = None
    discount_percentage: float | None = None
    start_date: date | None = None
    end_date: date | None = None
    promotion_type: str | None = None
    status: str