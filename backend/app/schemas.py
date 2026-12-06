"""Request validation models (responses are plain dicts so money serialises as JSON numbers)."""
import re
from datetime import date
from decimal import Decimal
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")


class In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


def _gstin(v):
    if not v:
        return None
    v = v.upper()
    if not GSTIN_RE.match(v):
        raise ValueError("GSTIN must be 15 characters in the standard format, e.g. 29ABCDE1234F1Z5")
    return v


class BusinessIn(In):
    name: str = Field(min_length=1, max_length=200)
    owner_name: str = Field(min_length=1, max_length=200)
    business_type: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, pattern=EMAIL)
    address: Optional[str] = None
    gstin: Optional[str] = None

    @field_validator("gstin")
    @classmethod
    def _check_gstin(cls, v):
        return _gstin(v)


class BusinessUpdate(In):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    owner_name: Optional[str] = Field(None, min_length=1, max_length=200)
    business_type: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, pattern=EMAIL)
    address: Optional[str] = None
    gstin: Optional[str] = None
    currency: Optional[str] = Field(None, min_length=3, max_length=5)
    date_format: Optional[Literal["DD/MM/YYYY", "MM/DD/YYYY", "YYYY-MM-DD"]] = None
    invoice_prefix: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9]{1,10}$")
    po_prefix: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9]{1,10}$")
    default_tax_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    low_stock_threshold: Optional[int] = Field(None, ge=0, le=1_000_000)
    terms: Optional[str] = None

    @field_validator("gstin")
    @classmethod
    def _check_gstin(cls, v):
        return _gstin(v)


class ProfileIn(In):
    full_name: str = Field(min_length=1, max_length=200)


class CategoryIn(In):
    name: str = Field(min_length=1, max_length=100)


class ProductBase(In):
    name: str = Field(min_length=1, max_length=200)
    sku: str = Field(min_length=1, max_length=80)
    barcode: Optional[str] = Field(None, max_length=80)
    category_id: Optional[UUID] = None
    description: Optional[str] = None
    unit: str = Field("pcs", min_length=1, max_length=20)
    purchase_price: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    selling_price: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    tax_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    min_stock: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=3)
    is_active: bool = True


class ProductCreate(ProductBase):
    opening_stock: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=3)


class PartyIn(In):
    name: str = Field(min_length=1, max_length=200)
    contact_person: Optional[str] = Field(None, max_length=200)
    phone: Optional[str] = Field(None, pattern=r"^[0-9+()\-\s]{7,20}$")
    email: Optional[str] = Field(None, pattern=EMAIL)
    address: Optional[str] = None
    gstin: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("gstin")
    @classmethod
    def _check_gstin(cls, v):
        return _gstin(v)

    @field_validator("phone", "email", mode="before")
    @classmethod
    def _blank(cls, v):
        return v or None


class ItemIn(In):
    product_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    unit_price: Optional[Decimal] = Field(None, ge=0, max_digits=14, decimal_places=2)
    discount: Decimal = Field(Decimal("0"), ge=0, max_digits=14, decimal_places=2)  # amount, not %
    tax_rate: Optional[Decimal] = Field(None, ge=0, le=100)


METHODS = Literal["Cash", "UPI", "Bank Transfer", "Card", "Other"]


class PaymentInline(In):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: METHODS = "Cash"
    reference: Optional[str] = Field(None, max_length=100)


class PurchaseIn(In):
    supplier_id: UUID
    order_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None
    status: Literal["Draft", "Pending"] = "Pending"
    items: List[ItemIn] = Field(min_length=1, max_length=200)


class ReceiveItem(In):
    item_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)


class ReceiveIn(In):
    items: Optional[List[ReceiveItem]] = None  # None => receive everything outstanding


class SaleIn(In):
    customer_id: Optional[UUID] = None
    sale_date: Optional[date] = None
    due_date: Optional[date] = None
    notes: Optional[str] = None
    status: Literal["Draft", "Completed"] = "Completed"
    items: List[ItemIn] = Field(min_length=1, max_length=200)
    payment: Optional[PaymentInline] = None


class PaymentIn(In):
    kind: Literal["sale", "purchase"]
    doc_id: UUID
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: METHODS = "Cash"
    reference: Optional[str] = Field(None, max_length=100)
    paid_on: Optional[date] = None
    notes: Optional[str] = None


class StockMoveIn(In):
    product_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    reason: Optional[str] = Field(None, max_length=300)
    unit_cost: Optional[Decimal] = Field(None, ge=0, max_digits=14, decimal_places=2)


class AdjustIn(In):
    product_id: UUID
    new_quantity: Decimal = Field(ge=0, max_digits=14, decimal_places=3)
    reason: str = Field(min_length=3, max_length=300)


class InviteIn(In):
    email: str = Field(pattern=EMAIL)
    role: Literal["admin", "staff"] = "staff"
    permissions: Optional[List[str]] = None

    @field_validator("email")
    @classmethod
    def _lower(cls, v):
        return v.lower()


class MemberUpdate(In):
    role: Optional[Literal["admin", "staff"]] = None
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
