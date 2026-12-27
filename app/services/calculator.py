from __future__ import annotations

import math
from typing import Any, Optional

# Conversion factors to square feet
UNIT_TO_SQFT: dict[str, tuple[str, float]] = {
    "sqft": ("Square Feet (sq.ft)", 1.0),
    "sqyd": ("Square Yards / Gaj (sq.yd)", 9.0),
    "sqm": ("Square Meters (sq.m)", 10.7639104),
    "guntha": ("Guntha (MH / KA / GJ)", 1089.0),
    "cent": ("Cent (TN / KL / AP)", 435.6),
    "acre": ("Acre", 43560.0),
    "hectare": ("Hectare", 107639.104),
    "bigha": ("Bigha (Pucca / North India)", 27225.0),
}

# Approximate male/standard stamp duty + registration fee percentages by state
STATE_STAMP_DUTY: dict[str, dict[str, Any]] = {
    "Maharashtra": {"stamp_pct": 6.0, "reg_pct": 1.0, "reg_cap_inr": 30000, "note": "Includes 1% metro cess in Pune/Mumbai; women buyers get 1% concession on residential transfers."},
    "Karnataka": {"stamp_pct": 5.6, "reg_pct": 1.0, "reg_cap_inr": None, "note": "5% stamp duty + ~0.6% surcharge/cess for properties above ₹45L; 1% registration."},
    "Telangana": {"stamp_pct": 5.5, "reg_pct": 2.0, "reg_cap_inr": None, "note": "Combined stamp duty, transfer duty, and registration totals ~7.5% on market/circle value."},
    "Tamil Nadu": {"stamp_pct": 7.0, "reg_pct": 2.0, "reg_cap_inr": None, "note": "7% stamp duty + 2% registration fee on guideline or agreement value, whichever is higher."},
    "Gujarat": {"stamp_pct": 4.9, "reg_pct": 1.0, "reg_cap_inr": None, "note": "4.9% stamp duty; women buyers are exempt from the 1% registration fee."},
    "Uttar Pradesh": {"stamp_pct": 7.0, "reg_pct": 1.0, "reg_cap_inr": None, "note": "7% stamp duty (6% for women up to ₹10L slab) + 1% registration fee."},
}


def format_inr(amount: int | float) -> str:
    """Format an INR amount cleanly in Lakhs / Crores for Indian real-estate UX."""
    val = float(amount)
    if val >= 10_000_000:
        return f"₹{val / 10_000_000:.2f} Cr"
    if val >= 100_000:
        return f"₹{val / 100_000:.2f} Lakh"
    return f"₹{int(round(val)):,}"


def convert_land_area(
    value: float,
    from_unit: str,
    price_per_sqft: Optional[float] = None,
    state: str = "Maharashtra",
) -> dict[str, Any]:
    unit_key = from_unit.strip().lower()
    if unit_key not in UNIT_TO_SQFT:
        unit_key = "sqft"

    source_label, factor = UNIT_TO_SQFT[unit_key]
    area_sqft = value * factor

    conversions = []
    for key, (label, unit_factor) in UNIT_TO_SQFT.items():
        converted = area_sqft / unit_factor
        conversions.append(
            {
                "key": key,
                "label": label,
                "value": round(converted, 4 if converted < 10 else 2),
            }
        )

    cost_breakdown = None
    if price_per_sqft is not None and price_per_sqft > 0:
        base_price = area_sqft * price_per_sqft
        duty_cfg = STATE_STAMP_DUTY.get(state, STATE_STAMP_DUTY["Maharashtra"])
        stamp_duty = base_price * (duty_cfg["stamp_pct"] / 100.0)
        reg_fee = base_price * (duty_cfg["reg_pct"] / 100.0)
        if duty_cfg["reg_cap_inr"] is not None:
            reg_fee = min(reg_fee, float(duty_cfg["reg_cap_inr"]))
        legal_due_diligence = 25000.0
        total_landed_cost = base_price + stamp_duty + reg_fee + legal_due_diligence
        cost_breakdown = {
            "state": state,
            "base_price_inr": int(round(base_price)),
            "base_price_formatted": format_inr(base_price),
            "stamp_pct": duty_cfg["stamp_pct"],
            "stamp_duty_inr": int(round(stamp_duty)),
            "stamp_duty_formatted": format_inr(stamp_duty),
            "reg_pct": duty_cfg["reg_pct"],
            "reg_fee_inr": int(round(reg_fee)),
            "reg_fee_formatted": format_inr(reg_fee),
            "legal_fee_formatted": format_inr(legal_due_diligence),
            "total_cost_inr": int(round(total_landed_cost)),
            "total_cost_formatted": format_inr(total_landed_cost),
            "note": duty_cfg["note"],
        }

    return {
        "input_value": value,
        "from_unit": unit_key,
        "from_label": source_label,
        "area_sqft": round(area_sqft, 2),
        "conversions": conversions,
        "cost_breakdown": cost_breakdown,
    }


def calculate_plot_emi(
    property_price_inr: float,
    down_payment_pct: float = 25.0,
    interest_rate_pct: float = 9.15,
    tenure_years: int = 15,
) -> dict[str, Any]:
    """Calculate Indian Plot Loan EMI (banks typically finance 70-75% LTV on NA/authority plots)."""
    price = max(100_000.0, float(property_price_inr))
    dp_pct = min(80.0, max(10.0, float(down_payment_pct)))
    rate = min(20.0, max(1.0, float(interest_rate_pct)))
    years = min(25, max(1, int(tenure_years)))

    down_payment = price * (dp_pct / 100.0)
    loan_amount = price - down_payment
    months = years * 12
    monthly_rate = rate / (12.0 * 100.0)

    factor = math.pow(1.0 + monthly_rate, months)
    monthly_emi = loan_amount * monthly_rate * factor / (factor - 1.0)
    total_payable = monthly_emi * months
    total_interest = total_payable - loan_amount
    recommended_monthly_income = monthly_emi * 2.5

    return {
        "property_price_inr": int(round(price)),
        "property_price_formatted": format_inr(price),
        "down_payment_pct": round(dp_pct, 1),
        "down_payment_inr": int(round(down_payment)),
        "down_payment_formatted": format_inr(down_payment),
        "loan_amount_inr": int(round(loan_amount)),
        "loan_amount_formatted": format_inr(loan_amount),
        "ltv_pct": round(100.0 - dp_pct, 1),
        "interest_rate_pct": round(rate, 2),
        "tenure_years": years,
        "monthly_emi_inr": int(round(monthly_emi)),
        "monthly_emi_formatted": f"₹{int(round(monthly_emi)):,}/mo",
        "total_interest_inr": int(round(total_interest)),
        "total_interest_formatted": format_inr(total_interest),
        "total_payable_inr": int(round(total_payable)),
        "total_payable_formatted": format_inr(total_payable),
        "recommended_income_formatted": f"₹{int(round(recommended_monthly_income)):,}/mo",
        "principal_share_pct": round((loan_amount / total_payable) * 100.0, 1),
        "interest_share_pct": round((total_interest / total_payable) * 100.0, 1),
        "note": "Indian banks (SBI, HDFC, ICICI) typically fund up to 70–75% LTV on NA / Authority-approved residential plots; agricultural parcels generally require self-funding.",
    }
