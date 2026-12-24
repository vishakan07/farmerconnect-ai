from datetime import date, datetime
from typing import Optional, List, Any
from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = ""
    password: str = Field(min_length=6)
    role: str = Field(pattern="^(farmer|buyer|admin)$")
    district: str = ""
    state: str = "Tamil Nadu"
    language: str = "en"
    business_name: str = ""


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    phone: str
    role: str
    district: str
    state: str
    language: str
    contact_consent: bool
    is_verified: bool
    is_demo: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ListingIn(BaseModel):
    crop_name: str
    variety: str = ""
    quantity_kg: float = Field(gt=0)
    quality_grade: str = "A"
    expected_price_per_kg: float = Field(ge=0)
    location_name: str = ""
    district: str = ""
    lat: float = 0.0
    lng: float = 0.0
    available_from: Optional[date] = None
    notes: str = ""


class ListingOut(ListingIn):
    id: str
    farmer_id: str
    farmer_name: str = ""
    status: str
    image_label: str = ""
    image_confidence: float = 0.0
    is_demo: bool
    created_at: datetime


class RequirementIn(BaseModel):
    crop_name: str
    quantity_kg: float = Field(gt=0)
    quality_grade_min: str = "B"
    max_price_per_kg: float = Field(ge=0)
    delivery_location: str = ""
    district: str = ""
    lat: float = 0.0
    lng: float = 0.0
    required_by: Optional[date] = None
    notes: str = ""


class RequirementOut(RequirementIn):
    id: str
    buyer_id: str
    buyer_name: str = ""
    buyer_business: str = ""
    status: str
    is_demo: bool
    created_at: datetime


class OfferIn(BaseModel):
    listing_id: str
    requirement_id: str = ""
    offered_price_per_kg: float = Field(gt=0)
    quantity_kg: float = Field(gt=0)
    message: str = ""


class OfferOut(OfferIn):
    id: str
    buyer_id: str
    farmer_id: str
    status: str
    is_demo: bool
    created_at: datetime
