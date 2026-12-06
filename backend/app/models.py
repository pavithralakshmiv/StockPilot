import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, MetaData, Numeric, String, Text,
                        UniqueConstraint, Uuid)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    metadata = MetaData(schema="stockpilot_app")

def pk():
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def biz_fk():
    return mapped_column(Uuid, ForeignKey("businesses.id", ondelete="CASCADE"), index=True)


MONEY = Numeric(14, 2)
QTY = Numeric(14, 3)


class Business(Base):
    __tablename__ = "businesses"
    id: Mapped[uuid.UUID] = pk()
    name: Mapped[str] = mapped_column(String(200))
    owner_name: Mapped[str] = mapped_column(String(200))
    business_type: Mapped[Optional[str]] = mapped_column(String(100))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(200))
    address: Mapped[Optional[str]] = mapped_column(Text)
    gstin: Mapped[Optional[str]] = mapped_column(String(15))
    currency: Mapped[str] = mapped_column(String(5), default="INR")
    date_format: Mapped[str] = mapped_column(String(20), default="DD/MM/YYYY")
    invoice_prefix: Mapped[str] = mapped_column(String(10), default="INV")
    po_prefix: Mapped[str] = mapped_column(String(10), default="PO")
    invoice_seq: Mapped[int] = mapped_column(Integer, default=0)
    po_seq: Mapped[int] = mapped_column(Integer, default=0)
    default_tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("18"))
    low_stock_threshold: Mapped[int] = mapped_column(Integer, default=10)
    terms: Mapped[Optional[str]] = mapped_column(Text, default="Goods once sold will not be taken back. Payment due as agreed.")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Member(Base):
    __tablename__ = "business_members"
    __table_args__ = (UniqueConstraint("business_id", "user_id", name="uq_member_business_user"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(200))
    full_name: Mapped[Optional[str]] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), default="staff")  # admin | staff
    permissions: Mapped[Optional[list]] = mapped_column(JSON)  # staff only; None => defaults
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Invite(Base):
    __tablename__ = "staff_invites"
    __table_args__ = (UniqueConstraint("business_id", "email", name="uq_invite_business_email"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    email: Mapped[str] = mapped_column(String(200), index=True)
    role: Mapped[str] = mapped_column(String(10), default="staff")
    permissions: Mapped[Optional[list]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|accepted|revoked
    invited_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("business_id", "name", name="uq_category_name"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("business_id", "sku", name="uq_product_sku"),
                      Index("ix_product_biz_name", "business_id", "name"))
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("categories.id", ondelete="SET NULL"))
    sku: Mapped[str] = mapped_column(String(80))
    barcode: Mapped[Optional[str]] = mapped_column(String(80), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(String(20), default="pcs")
    purchase_price: Mapped[Decimal] = mapped_column(MONEY, default=0)
    selling_price: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    current_stock: Mapped[Decimal] = mapped_column(QTY, default=0)
    min_stock: Mapped[Decimal] = mapped_column(QTY, default=0)
    image_url: Mapped[Optional[str]] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    category = relationship("Category")


class PartyMixin:
    name: Mapped[str] = mapped_column(String(200))
    contact_person: Mapped[Optional[str]] = mapped_column(String(200))
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(200))
    address: Mapped[Optional[str]] = mapped_column(Text)
    gstin: Mapped[Optional[str]] = mapped_column(String(15))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Supplier(PartyMixin, Base):
    __tablename__ = "suppliers"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()


class Customer(PartyMixin, Base):
    __tablename__ = "customers"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()


class Purchase(Base):
    __tablename__ = "purchases"
    __table_args__ = (UniqueConstraint("business_id", "number", name="uq_purchase_number"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    supplier_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("suppliers.id"), index=True)
    number: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="Draft")
    order_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    discount_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    supplier = relationship("Supplier")
    items = relationship("PurchaseItem", cascade="all, delete-orphan", order_by="PurchaseItem.position")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"
    id: Mapped[uuid.UUID] = pk()
    purchase_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("purchases.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    quantity: Mapped[Decimal] = mapped_column(QTY)
    received_qty: Mapped[Decimal] = mapped_column(QTY, default=0)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    discount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    line_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    product = relationship("Product")


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (UniqueConstraint("business_id", "number", name="uq_sale_number"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("customers.id"), index=True)
    number: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="Draft")
    sale_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    subtotal: Mapped[Decimal] = mapped_column(MONEY, default=0)
    discount_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    paid_amount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    customer = relationship("Customer")
    items = relationship("SaleItem", cascade="all, delete-orphan", order_by="SaleItem.position")


class SaleItem(Base):
    __tablename__ = "sale_items"
    id: Mapped[uuid.UUID] = pk()
    sale_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sales.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    sku: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[Decimal] = mapped_column(QTY)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    cost_price: Mapped[Decimal] = mapped_column(MONEY, default=0)
    discount: Mapped[Decimal] = mapped_column(MONEY, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0)
    line_total: Mapped[Decimal] = mapped_column(MONEY, default=0)
    product = relationship("Product")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (Index("ix_payment_biz_date", "business_id", "paid_on"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    kind: Mapped[str] = mapped_column(String(10))  # sale | purchase
    sale_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("sales.id"), index=True)
    purchase_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, ForeignKey("purchases.id"), index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    method: Mapped[str] = mapped_column(String(20))
    reference: Mapped[Optional[str]] = mapped_column(String(100))
    paid_on: Mapped[date] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sale = relationship("Sale")
    purchase = relationship("Purchase")


class InventoryTxn(Base):
    __tablename__ = "inventory_transactions"
    __table_args__ = (Index("ix_txn_biz_created", "business_id", "created_at"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12))  # in | out | adjustment
    quantity: Mapped[Decimal] = mapped_column(QTY)  # signed
    balance_after: Mapped[Decimal] = mapped_column(QTY)
    unit_cost: Mapped[Optional[Decimal]] = mapped_column(MONEY)
    reason: Mapped[Optional[str]] = mapped_column(String(300))
    ref_type: Mapped[Optional[str]] = mapped_column(String(20))
    ref_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    product = relationship("Product")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notif_biz_read", "business_id", "is_read"),)
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[Optional[str]] = mapped_column(Text)
    ref_type: Mapped[Optional[str]] = mapped_column(String(20))
    ref_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    dedupe_key: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = pk()
    business_id: Mapped[uuid.UUID] = biz_fk()
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[Optional[str]] = mapped_column(String(60))
    detail: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
