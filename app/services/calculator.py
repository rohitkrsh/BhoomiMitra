from __future__ import annotations

import math
from typing import Any, Optional

# Conversion factors to square feet (Bihar / Gaya Magadh standards first)
UNIT_TO_SQFT: dict[str, tuple[str, float]] = {
    "katha": ("Katha (Gaya / Patna — 3.125 Decimal)", 1361.25),
    "decimal": ("Decimal / Dismil (Bihar Standard)", 435.6),
    "dhur": ("Dhur (Bihar — 1/20 Katha)", 68.0625),
    "bigha": ("Bigha (Bihar — 20 Katha)", 27225.0),
    "sqft": ("Square Feet (sq.ft)", 1.0),
    "sqyd": ("Square Yards / Gaj (sq.yd)", 9.0),
    "sqm": ("Square Meters (sq.m)", 10.7639104),
    "acre": ("Acre (100 Decimal)", 43560.0),
}

# Bihar MVR Stamp Duty + Registration fee estimates by zone/corridor
STATE_STAMP_DUTY: dict[str, dict[str, Any]] = {
    "Gaya Municipal (Urban)": {
        "stamp_pct": 6.3,
        "reg_pct": 2.0,
        "reg_cap_inr": None,
        "note": "Bihar urban/municipal rate (~6.3% stamp duty + 2% registration on Bihar MVR or sale value). Women buyers get stamp duty concessions when buying from women/men under Bihar Nibandhan rules.",
    },
    "Bodh Gaya / Nagar Parishad": {
        "stamp_pct": 6.3,
        "reg_pct": 2.0,
        "reg_cap_inr": None,
        "note": "Applies to Bodh Gaya Nagar Parishad & Domuhan urban corridor (~6.3% stamp duty + 2% registration on official Bihar MVR circle rate).",
    },
    "Gaya Rural (Gram Panchayat)": {
        "stamp_pct": 6.0,
        "reg_pct": 2.0,
        "reg_cap_inr": None,
        "note": "Bihar rural Gram Panchayat zones (Cherki outer, Dobhi, Sujata green belt) carry ~6.0% stamp duty + 2% registration without urban local-body surcharge.",
    },
    "Patna Municipal (Urban)": {
        "stamp_pct": 6.3,
        "reg_pct": 2.0,
        "reg_cap_inr": None,
        "note": "Greater Patna / Bihta–Danapur urban rate (~6.3% stamp duty + 2% registration on Bihar MVR value).",
    },
    "Rajgir / Nalanda": {
        "stamp_pct": 6.0,
        "reg_pct": 2.0,
        "reg_cap_inr": None,
        "note": "Rajgir–Nalanda corridor (~6.0% stamp duty + 2% registration in rural belts; ~6.3% within Nagar Parishad limits).",
    },
}

DEFAULT_BIHAR_DUTY = STATE_STAMP_DUTY["Gaya Municipal (Urban)"]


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
    state: str = "Gaya Municipal (Urban)",
) -> dict[str, Any]:
    unit_key = from_unit.strip().lower()
    if unit_key not in UNIT_TO_SQFT:
        unit_key = "katha"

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
        duty_cfg = STATE_STAMP_DUTY.get(state, DEFAULT_BIHAR_DUTY)
        stamp_duty = base_price * (duty_cfg["stamp_pct"] / 100.0)
        reg_fee = base_price * (duty_cfg["reg_pct"] / 100.0)
        if duty_cfg["reg_cap_inr"] is not None:
            reg_fee = min(reg_fee, float(duty_cfg["reg_cap_inr"]))
        legal_due_diligence = 18000.0
        total_landed_cost = base_price + stamp_duty + reg_fee + legal_due_diligence
        cost_breakdown = {
            "state": state if state in STATE_STAMP_DUTY else "Gaya Municipal (Urban)",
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
    """Calculate Bihar Plot Loan EMI (SBI, PNB, HDFC typically finance 70-75% LTV on approved plots)."""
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
        "note": "Banks in Bihar (SBI, PNB, HDFC, ICICI) typically fund up to 70–75% LTV on Bihar RERA / Municipal-approved residential plots with clear Jamabandi & LPC; agricultural/farmhouse land usually requires self-funding.",
    }
