from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import Database
from app.main import create_app
from app.services.calculator import calculate_plot_emi, convert_land_area, format_inr


def _build_minimal_pdf(text_content: str) -> bytes:
    """Create a valid single-page PDF containing text_content using pure Python/pypdf."""
    safe = text_content.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    # Construct a minimal valid PDF 1.4 with a Helvetica font and text stream
    stream = f"BT /F1 12 Tf 40 720 Td ({safe}) Tj ET".encode("latin-1", errors="ignore")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return buf.getvalue()


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_bhoomimitra.db"
    test_db = Database(db_file)
    app = create_app(database=test_db)
    with TestClient(app) as test_client:
        yield test_client


def _login(client: TestClient, email: str, password: str) -> None:
    resp = client.post(
        "/login",
        data={"email": email, "password": password, "next_url": ""},
        follow_redirects=False,
    )
    assert resp.status_code == 303


def test_public_pages_and_leaflet_map_render(client: TestClient) -> None:
    for path in ["/", "/plots", "/plots/1", "/plots/1/report", "/compare", "/post-land", "/agents", "/advisor", "/documents", "/guides", "/login", "/register"]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"

    plots_page = client.get("/plots").text
    assert "leaflet.js" in plots_page
    assert "plots-leaflet-map" in plots_page
    assert "18.5913" in plots_page  # Seeded Pune coordinate
    assert "Save Search Alert" in plots_page

    detail_page = client.get("/plots/1").text
    assert "detail-leaflet-map" in detail_page
    assert "Printable Legal PDF Report" in detail_page
    assert "5-Year Locality Price Trend" in detail_page
    assert "Locality Ratings" in detail_page
    assert "Plot Loan EMI Calculator" in detail_page


def test_api_health_and_seeded_inventory(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["stats"]["total_plots"] >= 8
    assert payload["stats"]["total_agents"] >= 6

    plots_resp = client.get("/api/plots", params={"state": "Maharashtra"})
    assert plots_resp.status_code == 200
    data = plots_resp.json()
    assert data["count"] >= 2
    assert all(p["state"] == "Maharashtra" for p in data["items"])
    assert all("latitude" in p and "longitude" in p for p in data["items"])


def test_htmx_plot_filtering_syncs_map_data(client: TestClient) -> None:
    resp = client.get("/partials/plots", params={"state": "Karnataka", "max_budget_lakhs": "80"})
    assert resp.status_code == 200
    assert "AeroMeadows" in resp.text
    assert "window.updatePlotsMap" in resp.text

    agent_resp = client.get("/partials/agents", params={"state": "Telangana"})
    assert agent_resp.status_code == 200
    assert "Vikram Reddy" in agent_resp.text


def test_buyer_auth_dashboard_shortlist_and_portal_guard(client: TestClient) -> None:
    # Unauthenticated portal access redirects to /login
    unauth = client.get("/portal", follow_redirects=False)
    assert unauth.status_code == 303
    assert "/login" in unauth.headers["location"]

    # Login as seeded Buyer
    _login(client, "buyer@bhoomimitra.in", "buyer123")
    me = client.get("/api/me").json()
    assert me["authenticated"] is True
    assert me["user"]["role"] == "buyer"

    # Buyer can view dashboard
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert "Aarav Mehta" in dash.text

    # Buyer is blocked (403) from Agent Portal
    forbidden = client.get("/portal")
    assert forbidden.status_code == 403
    assert "RERA Agent Account Required" in forbidden.text

    # Toggle shortlist bookmark on Plot #2
    save_on = client.post("/partials/plots/2/save")
    assert save_on.status_code == 200
    assert "Shortlisted" in save_on.text

    save_off = client.post("/partials/plots/2/save")
    assert save_off.status_code == 200
    assert "Shortlist" in save_off.text

    # Logout clears session
    client.post("/logout", follow_redirects=False)
    assert client.get("/api/me").json()["authenticated"] is False


def test_register_new_agent_and_portal_workflows(client: TestClient) -> None:
    reg = client.post(
        "/register",
        data={
            "name": "Suresh Kulkarni",
            "email": "suresh.agent@example.com",
            "phone": "+91 98220 99999",
            "password": "securepassword",
            "role": "agent",
            "city": "Pune",
            "state": "Maharashtra",
        },
        follow_redirects=False,
    )
    assert reg.status_code == 303
    assert reg.headers["location"] == "/portal"

    portal = client.get("/portal")
    assert portal.status_code == 200
    assert "Suresh Kulkarni" in portal.text

    # Book a consultation then update its status as authenticated agent
    book_resp = client.post(
        "/partials/consultations",
        data={
            "buyer_name": "Aarav Joshi",
            "buyer_phone": "+91 98100 12345",
            "buyer_email": "aarav@example.com",
            "preferred_city": "Pune",
            "budget_range": "₹60L - ₹80L",
            "land_type": "NA Approved Plot",
            "message": "Need 7/12 & PMRDA layout review.",
            "agent_id": "1",
            "plot_id": "1",
        },
    )
    assert book_resp.status_code == 200
    assert "Consultation Confirmed" in book_resp.text

    consultations = client.get("/api/consultations").json()["items"]
    created = next(c for c in consultations if c["buyer_name"] == "Aarav Joshi")

    status_resp = client.post(
        f"/partials/consultations/{created['id']}/status",
        data={"status": "Scheduled"},
    )
    assert status_resp.status_code == 200
    assert "Scheduled" in status_resp.text

    # Publish a geo-tagged plot via Agent Portal
    pub_resp = client.post(
        "/portal/plots",
        data={
            "title": "Verdant Hills PMRDA NA Plot — Talegaon",
            "state": "Maharashtra",
            "city": "Pune",
            "locality": "Talegaon Dabhade",
            "land_type": "NA Approved Plot",
            "area_sqft": "2000",
            "area_display": "2,000 sq.ft (1.84 Guntha)",
            "price_inr": "5400000",
            "rera_id": "MahaRERA P52100099999",
            "title_status": "Clear Title • 30-Yr EC Checked",
            "zoning": "Residential (R-Zone)",
            "road_width_ft": "30",
            "water_source": "Municipal + Borewell",
            "electricity": "3-Phase Available",
            "highlights": "Expressway access, Clear Mojani survey",
            "description": "Clean residential NA plot near Talegaon MIDC and Mumbai-Pune Expressway.",
            "agent_id": "1",
            "latitude": "18.7376",
            "longitude": "73.6758",
        },
        follow_redirects=False,
    )
    assert pub_resp.status_code == 303
    assert pub_resp.headers["location"] == "/portal?created=plot"

    plots = client.get("/api/plots", params={"q": "Talegaon"}).json()
    assert plots["count"] == 1
    assert plots["items"][0]["price_per_sqft"] == 2700
    assert pytest.approx(plots["items"][0]["latitude"], rel=1e-4) == 18.7376
    assert pytest.approx(plots["items"][0]["longitude"], rel=1e-4) == 73.6758


def test_pdf_and_text_document_legal_analyzer(client: TestClient) -> None:
    # 1. Real PDF upload with clean 7/12 + NA text via REST API
    clean_pdf_bytes = _build_minimal_pdf(
        "Maharashtra 7/12 Utara Survey No 142/2/B Collector NA Order Freehold Class-1 MahaRERA P52100051290 Nil Encumbrance 2178 sqft"
    )
    upload_resp = client.post(
        "/api/documents/analyze",
        files={"file": ("pune_7_12_sample.pdf", clean_pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    rep = upload_resp.json()["report"]
    assert rep["page_count"] == 1
    assert rep["safety_score"] >= 75
    assert len(rep["green_signals"]) >= 2
    assert len(rep["red_flags"]) == 0
    assert "P52100051290" in rep["entities"]["rera_ids"]

    # 2. Risky document pasted via HTMX endpoint
    risky_resp = client.post(
        "/partials/documents/analyze",
        data={
            "document_label": "risky_gpa.txt",
            "pasted_text": (
                "Draft Agreement to Sell for Gram Panchayat layout Survey No 88/4 via General Power of Attorney (GPA holder). "
                "7/12 shows Class-2 restricted tenure, active Bank Loan pending equitable mortgage, and court stay litigation near FTL buffer."
            ),
        },
    )
    assert risky_resp.status_code == 200
    assert "High Caution" in risky_resp.text
    assert "Red Flags" in risky_resp.text


def test_ai_advisor_and_land_calculators(client: TestClient) -> None:
    api_resp = client.post(
        "/api/advisor/chat",
        json={"message": "I want an NA residential plot in Pune under 75 Lakh and need 7/12 & EC checks"},
    )
    assert api_resp.status_code == 200
    body = api_resp.json()
    assert body["detected_state"] == "Maharashtra"
    assert body["detected_budget_formatted"] == "₹75.00 Lakh"
    assert any("7/12" in chk for chk in body["legal_checks"])

    res = convert_land_area(value=1.0, from_unit="acre", price_per_sqft=1000.0, state="Maharashtra")
    assert res["area_sqft"] == 43560.0
    guntha = next(c for c in res["conversions"] if c["key"] == "guntha")
    assert guntha["value"] == 40.0
    assert res["cost_breakdown"]["reg_fee_inr"] == 30000
    assert format_inr(6800000) == "₹68.00 Lakh"
    assert format_inr(13500000) == "₹1.35 Cr"

    emi = calculate_plot_emi(property_price_inr=6_800_000, down_payment_pct=25, interest_rate_pct=9.15, tenure_years=15)
    assert emi["loan_amount_inr"] == 5_100_000
    assert emi["monthly_emi_inr"] > 45_000


def test_99acres_filters_compare_emi_alerts_and_post_land(client: TestClient) -> None:
    # 1. Granular filters + sort via API and HTMX partial
    filtered = client.get(
        "/api/plots",
        params={"facing": "East", "corner_only": "true", "bank_approved_only": "true", "sort_by": "price_asc"},
    )
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) >= 1
    assert all(p["facing"] == "East" and p["is_corner"] and p["bank_approved"] for p in items)

    # 2. Side-by-side plot comparison page & API
    cmp_api = client.get("/api/plots/compare", params={"ids": "1,2,3"})
    assert cmp_api.status_code == 200
    assert cmp_api.json()["count"] == 3
    cmp_page = client.get("/compare", params={"ids": "1,2"})
    assert cmp_page.status_code == 200
    assert "5-Yr Locality Growth" in cmp_page.text

    # 3. EMI calculator HTMX partial & JSON API
    emi_partial = client.post(
        "/partials/tools/emi",
        data={"property_price_inr": "7200000", "down_payment_pct": "25", "interest_rate_pct": "9.15", "tenure_years": "15"},
    )
    assert emi_partial.status_code == 200
    assert "Estimated Monthly Plot Loan EMI" in emi_partial.text

    emi_api = client.post(
        "/api/tools/emi",
        json={"property_price_inr": 7200000, "down_payment_pct": 25, "interest_rate_pct": 9.15, "tenure_years": 15},
    )
    assert emi_api.status_code == 200
    assert emi_api.json()["ltv_pct"] == 75.0

    # 4. Buyer Saved Search Alerts on /plots -> /dashboard -> delete
    _login(client, "buyer@bhoomimitra.in", "buyer123")
    saved = client.post(
        "/partials/searches/save",
        data={"state": "Maharashtra", "land_type": "NA Approved Plot", "max_budget_lakhs": "80", "facing": "East"},
    )
    assert saved.status_code == 200
    assert "Alert Saved" in saved.text
    dash = client.get("/dashboard").text
    assert "Maharashtra" in dash
    assert "Saved Search Alerts (1)" in dash
    client.post("/logout", follow_redirects=False)

    # 5. Post Your Land free submission + visible in Agent Portal & API
    post_resp = client.post(
        "/post-land",
        data={
            "owner_name": "Kiran Patil",
            "owner_phone": "+91 98221 55443",
            "owner_email": "kiran@example.com",
            "seller_role": "Landowner",
            "title": "East-Facing NA Plot near Baner Link Road",
            "state": "Maharashtra",
            "city": "Pune",
            "locality": "Sus-Baner",
            "land_type": "NA Approved Plot",
            "area_sqft": "2400",
            "area_display": "2,400 sq.ft (2.2 Guntha)",
            "expected_price_inr": "8200000",
            "facing": "East",
            "is_corner": "1",
            "is_gated": "1",
            "rera_or_survey_no": "Survey 84/1A",
            "notes": "Collector NA order and 30-year EC ready.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303
    assert "/post-land?submitted=" in post_resp.headers["location"]

    subs_api = client.get("/api/land-submissions").json()
    assert subs_api["count"] >= 1
    assert any(s["owner_name"] == "Kiran Patil" for s in subs_api["items"])

    _login(client, "rajesh@bhoomimitra.in", "agent123")
    portal_html = client.get("/portal").text
    assert "Kiran Patil" in portal_html
    assert "East-Facing NA Plot near Baner Link Road" in portal_html
