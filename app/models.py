from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class LandPlotCreate(BaseModel):
    title: str = Field(..., min_length=4, max_length=140)
    state: str = Field(default="Bihar", min_length=2, max_length=60)
    city: str = Field(..., min_length=2, max_length=60)
    locality: str = Field(..., min_length=2, max_length=100)
    land_type: str = Field(..., min_length=2, max_length=50)
    area_sqft: float = Field(..., gt=0)
    area_display: str = Field(..., min_length=2, max_length=60)
    price_inr: int = Field(..., gt=0)
    rera_id: str = Field(default="Bihar RERA / Verification In Progress")
    title_status: str = Field(default="Clear Raiyati Title • Online Jamabandi Checked")
    zoning: str = Field(default="Residential (Gaya Planning Area)")
    road_width_ft: int = Field(default=25, ge=10)
    water_source: str = Field(default="Borewell & Municipal Line")
    electricity: str = Field(default="SBPDCL 3-Phase Available")
    highlights: str = Field(default="Clear road access, Amin surveyed boundary")
    description: str = Field(..., min_length=10, max_length=2000)
    agent_id: int = Field(..., ge=1)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class ConsultationCreate(BaseModel):
    buyer_name: str = Field(..., min_length=2, max_length=100)
    buyer_phone: str = Field(..., min_length=7, max_length=25)
    buyer_email: str = Field(default="", max_length=120)
    preferred_city: str = Field(default="Gaya", max_length=80)
    budget_range: str = Field(default="₹20L - ₹50L", max_length=60)
    land_type: str = Field(default="Residential Plot", max_length=60)
    message: str = Field(default="", max_length=1500)
    agent_id: Optional[int] = None
    plot_id: Optional[int] = None


class ConsultationStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(New|Scheduled|In Progress|Completed)$")


class AdvisorChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=1500)
    state: Optional[str] = None
    budget_lakhs: Optional[float] = None


class UnitConvertRequest(BaseModel):
    value: float = Field(..., gt=0)
    from_unit: str
    price_per_sqft: Optional[float] = Field(default=None, ge=0)
    state: str = Field(default="Gaya Municipal (Urban)")


class DocumentTextAnalyzeRequest(BaseModel):
    filename: str = Field(default="pasted-land-document.txt")
    text: str = Field(..., min_length=10, max_length=50000)


class EmiCalculateRequest(BaseModel):
    property_price_inr: float = Field(..., ge=100000)
    down_payment_pct: float = Field(default=25.0, ge=10.0, le=80.0)
    interest_rate_pct: float = Field(default=9.15, ge=1.0, le=20.0)
    tenure_years: int = Field(default=15, ge=1, le=25)


class LandSubmissionCreate(BaseModel):
    owner_name: str = Field(..., min_length=2, max_length=100)
    owner_phone: str = Field(..., min_length=7, max_length=25)
    owner_email: str = Field(default="", max_length=120)
    seller_role: str = Field(default="Landowner", max_length=50)
    title: str = Field(..., min_length=4, max_length=140)
    state: str = Field(default="Bihar", min_length=2, max_length=60)
    city: str = Field(..., min_length=2, max_length=60)
    locality: str = Field(..., min_length=2, max_length=100)
    land_type: str = Field(..., min_length=2, max_length=50)
    area_sqft: float = Field(..., gt=0)
    area_display: str = Field(..., min_length=2, max_length=60)
    expected_price_inr: int = Field(..., gt=0)
    facing: str = Field(default="East", max_length=30)
    is_corner: bool = False
    is_gated: bool = False
    rera_or_survey_no: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=1500)
