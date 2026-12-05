from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BusinessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    owner_name: str = Field(min_length=1, max_length=120)
    business_type: str | None = None


class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    sku: str = Field(min_length=1, max_length=64)
    barcode: str | None = None
    category: str | None = None
    description: str | None = None
    unit: str = "pcs"
    purchase_price: Decimal = Field(default=Decimal(0), ge=0)
    selling_price: Decimal = Field(default=Decimal(0), ge=0)
    min_stock: int = Field(default=0, ge=0)
    supplier_id: int | None = None
    image_url: str | None = None


class ProductCreate(ProductBase):
    opening_quantity: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):  # quantity is deliberately absent: stock only changes via movements
    name: str | None = None
    sku: str | None = None
    barcode: str | None = None
    category: str | None = None
    description: str | None = None
    unit: str | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0)
    selling_price: Decimal | None = Field(default=None, ge=0)
    min_stock: int | None = Field(default=None, ge=0)
    supplier_id: int | None = None
    image_url: str | None = None


class ProductOut(ProductBase, ORM):
    id: int
    quantity: int
    stock_status: str
    created_at: datetime


class MovementIn(BaseModel):
    product_id: int
    movement_type: Literal["IN", "OUT", "ADJUST"]
    quantity: int = Field(ge=0, description="IN/OUT: amount (>0). ADJUST: the new counted stock level.")
    reason: str | None = None
    reference: str | None = None


class MovementOut(ORM):
    id: int
    product_id: int
    movement_type: str
    quantity: int
    previous_stock: int
    updated_stock: int
    reason: str | None
    reference: str | None
    user_id: str
    created_at: datetime


class PartyIn(BaseModel):
    name: str = Field(min_length=1)
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    gstin: str | None = None
    notes: str | None = None


class SaleItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    discount: Decimal = Field(default=Decimal(0), ge=0)  # absolute amount on the line
    tax_rate: Decimal = Field(default=Decimal(0), ge=0, le=100)


Method = Literal["CASH", "UPI", "CARD", "BANK_TRANSFER", "OTHER"]


class SaleIn(BaseModel):
    customer_id: int | None = None
    items: list[SaleItemIn] = Field(min_length=1)
    paid_amount: Decimal = Field(default=Decimal(0), ge=0)
    payment_method: Method = "CASH"
    idempotency_key: str | None = None


class SaleItemOut(ORM):
    product_id: int
    quantity: int
    unit_price: Decimal
    discount: Decimal
    tax_rate: Decimal
    line_total: Decimal


class SaleOut(ORM):
    id: int
    invoice_no: str
    customer_id: int | None
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal
    paid_amount: Decimal
    payment_status: str
    created_at: datetime
    items: list[SaleItemOut]


class PaymentIn(BaseModel):
    amount: Decimal = Field(gt=0)
    method: Method = "CASH"


class PurchaseItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
    tax_rate: Decimal = Field(default=Decimal(0), ge=0, le=100)


class PurchaseIn(BaseModel):
    supplier_id: int
    items: list[PurchaseItemIn] = Field(min_length=1)


class ReceiveLine(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)


class ReceiveIn(BaseModel):
    lines: list[ReceiveLine] = Field(min_length=1)


class PurchaseItemOut(ORM):
    id: int
    product_id: int
    quantity: int
    received_quantity: int
    unit_cost: Decimal


class PurchaseOut(ORM):
    id: int
    po_number: str
    supplier_id: int
    status: str
    total: Decimal
    paid_amount: Decimal
    created_at: datetime
    items: list[PurchaseItemOut]
