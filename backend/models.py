from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from .database import Base


class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(String(64), primary_key=True)
    age = Column(String(32), nullable=True)
    gender = Column(String(32), nullable=True)
    city = Column(String(128), nullable=True)
    customer_segment = Column(String(128), nullable=True)
    preferred_category = Column(String(128), nullable=True)
    average_order_value = Column(Float, nullable=True)

    campaign_responses = relationship("CampaignResponse", back_populates="customer")


class Product(Base):
    __tablename__ = "products"

    product_id = Column(String(64), primary_key=True)
    product_name = Column(String(256), nullable=False)
    category = Column(String(128), nullable=True)
    brand = Column(String(128), nullable=True)
    cost_price = Column(Float, nullable=True)
    selling_price = Column(Float, nullable=True)
    profit_margin = Column(Float, nullable=True)

    inventory = relationship("Inventory", back_populates="product")
    daily_sales = relationship("DailySales", back_populates="product")
    promotions = relationship("Promotion", back_populates="product")


class Inventory(Base):
    __tablename__ = "inventory"
    __table_args__ = (UniqueConstraint("product_id", "store", name="uq_inventory_product_store"),)

    inventory_id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(64), ForeignKey("products.product_id"), nullable=False, index=True)
    store = Column(String(128), nullable=False)
    stock_quantity = Column(Integer, nullable=False, default=0)
    reorder_level = Column(Integer, nullable=True)
    last_updated = Column(DateTime, nullable=True)

    product = relationship("Product", back_populates="inventory")


class DailySales(Base):
    __tablename__ = "daily_sales"
    __table_args__ = (UniqueConstraint("product_id", "sales_date", name="uq_daily_sales_product_date"),)

    sales_id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(64), ForeignKey("products.product_id"), nullable=False, index=True)
    sales_date = Column(Date, nullable=False, index=True)
    units_sold = Column(Integer, nullable=False, default=0)
    revenue = Column(Float, nullable=False, default=0)

    product = relationship("Product", back_populates="daily_sales")


class Promotion(Base):
    __tablename__ = "promotions"

    promotion_id = Column(String(64), primary_key=True)
    product_id = Column(String(64), ForeignKey("products.product_id"), nullable=False, index=True)
    discount_percentage = Column(Float, nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    promotion_type = Column(String(128), nullable=True)
    target_segment = Column(String(128), nullable=True)
    expected_revenue = Column(Float, nullable=True)
    expected_profit = Column(Float, nullable=True)
    status = Column(String(32), nullable=False, default="PENDING")

    product = relationship("Product", back_populates="promotions")
    campaign_responses = relationship("CampaignResponse", back_populates="promotion")


class CampaignResponse(Base):
    __tablename__ = "campaign_responses"

    response_id = Column(String(64), primary_key=True)
    customer_id = Column(String(64), ForeignKey("customers.customer_id"), nullable=False, index=True)
    promotion_id = Column(String(64), ForeignKey("promotions.promotion_id"), nullable=False, index=True)
    clicked = Column(Boolean, nullable=False, default=False)
    purchased = Column(Boolean, nullable=False, default=False)
    response_date = Column(Date, nullable=True)

    customer = relationship("Customer", back_populates="campaign_responses")
    promotion = relationship("Promotion", back_populates="campaign_responses")