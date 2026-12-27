from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import Database
from app.main import create_app
from app.services.calculator import calculate_plot_emi, convert_land_area, format_inr


def _build_minimal_pdf(text_content: str) -> bytes:
    """Create a valid single-page PDF containing text_content using pure Python."""
    safe = text_content.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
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


def test_public_pages_and_gaya_leaflet_map_render(client: TestClient) -> None:
    for path in ["/", "/plots", "/plots/1", "/plots/1/report", "/compare", "/post-land", "/advisors", "/agents", "/advisor", "/documents", "/guides", "/login", "/register"]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"

    plots_page = client.get("/plots").text
    assert "leaflet.js" in plots_page
    assert "plots-leaflet-map" in plots_page
    assert "24.7165" in plots_page  # Seeded Bodh Gaya / Domuhan coordinate
    assert "Save Search Alert" in plots_page

    detail_page = client.get("/plots/1").text
    assert "detail-leaflet-map" in detail_page
    assert "Printable Legal PDF Report" in detail_page
    assert "5-Year Locality Price Trend" in detail_page
    assert "Locality Ratings" in detail_page
    assert "Plot Loan EMI Calculator" in detail_page


def test_api_health_and_seeded_bihar_inventory(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["status"] == "ok"
    assert payload["stats"]["total_plots"] >= 8
    assert payload["stats"]["total_agents"] >= 6

    plots_resp = client.get("/api/plots", params={"state": "Bihar"})
    assert plots_resp.status_code == 200
    data = plots_resp.json()
    assert data["count"] >= 8
    assert all(p["state"] == "Bihar" for p in data["items"])
    assert all("latitude" in p and "longitude" in p for p in data["items"])

    gaya_plots = client.get("/api/plots", params={"city": "Gaya"}).json()
    assert gaya_plots["count"] >= 5

    advisors_api = client.get("/api/advisors", params={"city": "Gaya"}).json()
    assert advisors_api["count"] >= 3


def test_htmx_plot_and_advisor_filtering_syncs_map_data(client: TestClient) -> None:
    resp = client.get("/partials/plots", params={"city": "Bodh Gaya", "max_budget_lakhs": "50"})
    assert resp.status_code == 200
    assert "Bodhi Enclave" in resp.text
    assert "window.updatePlotsMap" in resp.text

    advisor_resp = client.get("/partials/advisors", params={"city": "Dobhi"})
    assert advisor_resp.status_code == 200
    assert "Amitabh Ranjan" in advisor_resp.text


def test_buyer_auth_dashboard_shortlist_and_portal_guard(client: TestClient) -> None:
    unauth = client.get("/portal", follow_redirects=False)
    assert unauth.status_code == 303
    assert "/login" in unauth.headers["location"]

    _login(client, "buyer@bhoomimitra.in", "buyer123")
    me = client.get("/api/me").json()
    assert me["authenticated"] is True
    assert me["user"]["role"] == "buyer"

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert "Rohan Kumar" in dash.text

    forbidden = client.get("/portal")
    assert forbidden.status_code == 403
    assert "Land Advisor Account Required" in forbidden.text

    save_on = client.post("/partials/plots/2/save")
    assert save_on.status_code == 200
    assert "Shortlisted" in save_on.text

    save_off = client.post("/partials/plots/2/save")
    assert save_off.status_code == 200
    assert "Shortlist" in save_off.text

    client.post("/logout", follow_redirects=False)
    assert client.get("/api/me").json()["authenticated"] is False


def test_register_new_advisor_and_portal_workflows(client: TestClient) -> None:
    reg = client.post(
        "/register",
        data={
            "name": "Manoj Kumar Tiwari",
            "email": "manoj.advisor@example.com",
            "phone": "+91 94310 99999",
            "password": "securepassword",
            "role": "agent",
            "city": "Gaya",
            "state": "Bihar",
        },
        follow_redirects=False,
    )
    assert reg.status_code == 303
    assert reg.headers["location"] == "/portal"

    portal = client.get("/portal")
    assert portal.status_code == 200
    assert "Manoj Kumar Tiwari" in portal.text

    book_resp = client.post(
        "/partials/consultations",
        data={
            "buyer_name": "Deepak Verma",
            "buyer_phone": "+91 98350 12345",
            "buyer_email": "deepak@example.com",
            "preferred_city": "Gaya",
            "budget_range": "₹30L - ₹45L",
            "land_type": "Residential Plot",
            "message": "Need Jamabandi Register-II and Gaya Airport corridor visit.",
            "agent_id": "1",
            "plot_id": "1",
        },
    )
    assert book_resp.status_code == 200
    assert "Consultation Confirmed" in book_resp.text

    consultations = client.get("/api/consultations").json()["items"]
    created = next(c for c in consultations if c["buyer_name"] == "Deepak Verma")

    status_resp = client.post(
        f"/partials/consultations/{created['id']}/status",
        data={"status": "Scheduled"},
    )
    assert status_resp.status_code == 200
    assert "Scheduled" in status_resp.text

    pub_resp = client.post(
        "/portal/plots",
        data={
            "title": "Kandi Nawada Raiyati Residential Plot — Gaya",
            "state": "Bihar",
            "city": "Gaya",
            "locality": "Kandi Nawada Bypass",
            "land_type": "Residential Plot",
            "area_sqft": "2042",
            "area_display": "1.5 Katha (4.69 Decimal / 2,042 sq.ft)",
            "price_inr": "2450000",
            "rera_id": "BRERAP00711-1/2025",
            "title_status": "Clear Raiyati Title • Online Jamabandi Checked",
            "zoning": "Residential (Gaya Planning Area)",
            "road_width_ft": "25",
            "water_source": "Borewell",
            "electricity": "SBPDCL 3-Phase Available",
            "highlights": "Bypass road access, Clear Amin Naksha",
            "description": "Clean residential Raiyati plot near Kandi Nawada Bypass in Gaya.",
            "agent_id": "1",
            "latitude": "24.8250",
            "longitude": "84.9920",
        },
        follow_redirects=False,
    )
    assert pub_resp.status_code == 303
    assert pub_resp.headers["location"] == "/portal?created=plot"

    plots = client.get("/api/plots", params={"q": "Kandi Nawada"}).json()
    assert plots["count"] == 1
    assert plots["items"][0]["city"] == "Gaya"
    assert pytest.approx(plots["items"][0]["latitude"], rel=1e-4) == 24.8250


def test_bihar_pdf_and_text_document_legal_analyzer(client: TestClient) -> None:
    clean_pdf_bytes = _build_minimal_pdf(
        "Bihar Bhumi Jamabandi Register-II Khata No 114 Khesra No 842 Raiyati Freehold BRERAP00412-1/2024 Nil Encumbrance LPC verified 2.5 Katha"
    )
    upload_resp = client.post(
        "/api/documents/analyze",
        files={"file": ("gaya_jamabandi_sample.pdf", clean_pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    rep = upload_resp.json()["report"]
    assert rep["page_count"] == 1
    assert rep["safety_score"] >= 75
    assert len(rep["green_signals"]) >= 2
    assert len(rep["red_flags"]) == 0
    assert "BRERAP00412-1/2024" in rep["entities"]["rera_ids"]

    risky_resp = client.post(
        "/partials/documents/analyze",
        data={
            "document_label": "gaya_risky_gair_mazarua.txt",
            "pasted_text": (
                "Unregistered agreement for Khata No 42 Khesra No 190 via General Power of Attorney (GPA holder). "
                "Jamabandi missing, Khatiyan mentions Gair Mazarua Khas, active Bank Loan pending equitable mortgage, and civil title suit litigation near Falgu bed."
            ),
        },
    )
    assert risky_resp.status_code == 200
    assert "High Caution" in risky_resp.text
    assert "Red Flags" in risky_resp.text


def test_bihar_ai_advisor_and_land_calculators(client: TestClient) -> None:
    api_resp = client.post(
        "/api/advisor/chat",
        json={"message": "I want a residential plot in Bodh Gaya under 50 Lakh and need Jamabandi & Gair Mazarua checks"},
    )
    assert api_resp.status_code == 200
    body = api_resp.json()
    assert body["detected_city"] == "Bodh Gaya"
    assert body["detected_budget_formatted"] == "₹50.00 Lakh"
    assert any("Jamabandi" in chk for chk in body["legal_checks"])

    # 1 Acre = 100 Decimal in Bihar, and 1 Katha (Gaya/Patna) = 1361.25 sq.ft
    res = convert_land_area(value=1.0, from_unit="acre", price_per_sqft=1000.0, state="Gaya Municipal (Urban)")
    assert res["area_sqft"] == 43560.0
    decimal_entry = next(c for c in res["conversions"] if c["key"] == "decimal")
    assert decimal_entry["value"] == 100.0
    katha_res = convert_land_area(value=1.0, from_unit="katha", state="Gaya Municipal (Urban)")
    assert katha_res["area_sqft"] == 1361.25
    assert format_inr(4800000) == "₹48.00 Lakh"
    assert format_inr(13500000) == "₹1.35 Cr"

    emi = calculate_plot_emi(property_price_inr=3_500_000, down_payment_pct=25, interest_rate_pct=9.15, tenure_years=15)
    assert emi["loan_amount_inr"] == 2_625_000
    assert emi["monthly_emi_inr"] > 25_000


def test_99acres_filters_compare_emi_alerts_and_post_land(client: TestClient) -> None:
    filtered = client.get(
        "/api/plots",
        params={"facing": "East", "corner_only": "true", "bank_approved_only": "true", "sort_by": "price_asc"},
    )
    assert filtered.status_code == 200
    items = filtered.json()["items"]
    assert len(items) >= 1
    assert all(p["facing"] == "East" and p["is_corner"] and p["bank_approved"] for p in items)

    cmp_api = client.get("/api/plots/compare", params={"ids": "1,2,3"})
    assert cmp_api.status_code == 200
    assert cmp_api.json()["count"] == 3
    cmp_page = client.get("/compare", params={"ids": "1,2"})
    assert cmp_page.status_code == 200
    assert "5-Yr Locality Growth" in cmp_page.text

    emi_partial = client.post(
        "/partials/tools/emi",
        data={"property_price_inr": "4800000", "down_payment_pct": "25", "interest_rate_pct": "9.15", "tenure_years": "15"},
    )
    assert emi_partial.status_code == 200
    assert "Estimated Monthly Plot Loan EMI" in emi_partial.text

    emi_api = client.post(
        "/api/tools/emi",
        json={"property_price_inr": 4800000, "down_payment_pct": 25, "interest_rate_pct": 9.15, "tenure_years": 15},
    )
    assert emi_api.status_code == 200
    assert emi_api.json()["ltv_pct"] == 75.0

    _login(client, "buyer@bhoomimitra.in", "buyer123")
    saved = client.post(
        "/partials/searches/save",
        data={"city": "Bodh Gaya", "land_type": "Residential Plot", "max_budget_lakhs": "50", "facing": "East"},
    )
    assert saved.status_code == 200
    assert "Alert Saved" in saved.text
    dash = client.get("/dashboard").text
    assert "Bodh Gaya" in dash
    assert "Saved Search Alerts (1)" in dash
    client.post("/logout", follow_redirects=False)

    post_resp = client.post(
        "/post-land",
        data={
            "owner_name": "Rakesh Kumar Sinha",
            "owner_phone": "+91 94312 55443",
            "owner_email": "rakesh.gaya@example.com",
            "seller_role": "Landowner",
            "title": "East-Facing Raiyati Plot near Domuhan, Bodh Gaya",
            "state": "Bihar",
            "city": "Bodh Gaya",
            "locality": "Domuhan",
            "land_type": "Residential Plot",
            "area_sqft": "2722",
            "area_display": "2 Katha (6.25 Decimal / 2,722 sq.ft)",
            "expected_price_inr": "3800000",
            "facing": "East",
            "is_corner": "1",
            "is_gated": "1",
            "rera_or_survey_no": "Khata 88, Khesra 412",
            "notes": "Updated Jamabandi Register-II and fresh LPC ready.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303
    assert "/post-land?submitted=" in post_resp.headers["location"]

    subs_api = client.get("/api/land-submissions").json()
    assert subs_api["count"] >= 1
    assert any(s["owner_name"] == "Rakesh Kumar Sinha" for s in subs_api["items"])

    # Non-Bihar state submissions are rejected (Bihar-only focus)
    reject_resp = client.post(
        "/api/land-submissions",
        json={
            "owner_name": "Test User",
            "owner_phone": "+91 98000 00000",
            "title": "Plot Outside Bihar",
            "state": "Maharashtra",
            "city": "Pune",
            "locality": "Baner",
            "land_type": "Residential Plot",
            "area_sqft": 2000,
            "area_display": "2,000 sq.ft",
            "expected_price_inr": 5000000,
        },
    )
    assert reject_resp.status_code == 422

    _login(client, "rajeshwar@bhoomimitra.in", "advisor123")
    portal_html = client.get("/portal").text
    assert "Rakesh Kumar Sinha" in portal_html
    assert "East-Facing Raiyati Plot near Domuhan, Bodh Gaya" in portal_html
