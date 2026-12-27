from __future__ import annotations

import json
from datetime import datetime, timezone

from app.database import Database, SEEDED_PLOT_COORDS, SEEDED_PLOT_ENRICHMENT
from app.services.auth import hash_password


def seed_database(database: Database) -> None:
    """Populate initial India-focused land agents, verified plots, guides, and demo users."""
    database.init_schema()

    if database.count_agents() == 0:
        _seed_core_inventory(database)

    _seed_demo_users(database)


def _seed_demo_users(database: Database) -> None:
    """Idempotently seed demo Buyer and Agent accounts for quick role testing."""
    if not database.get_user_by_email("buyer@bhoomimitra.in"):
        buyer = database.create_user(
            name="Aarav Mehta",
            email="buyer@bhoomimitra.in",
            phone="+91 98201 44510",
            password_hash=hash_password("buyer123"),
            role="buyer",
        )
        # Pre-save one featured plot for a richer Buyer Dashboard experience
        plots = database.list_plots(featured_only=True)
        if plots:
            database.toggle_saved_plot(int(buyer["id"]), int(plots[0]["id"]))

    rajesh = database.get_agent_by_slug("rajesh-deshmukh-pune")
    if rajesh and not database.get_user_by_email("rajesh@bhoomimitra.in"):
        database.create_user(
            name="Rajesh Deshmukh",
            email="rajesh@bhoomimitra.in",
            phone=str(rajesh["phone"]),
            password_hash=hash_password("agent123"),
            role="agent",
            agent_id=int(rajesh["id"]),
        )

    meera = database.get_agent_by_slug("meera-nair-bengaluru")
    if meera and not database.get_user_by_email("meera@bhoomimitra.in"):
        database.create_user(
            name="Meera Nair",
            email="meera@bhoomimitra.in",
            phone=str(meera["phone"]),
            password_hash=hash_password("agent123"),
            role="agent",
            agent_id=int(meera["id"]),
        )


def _seed_core_inventory(database: Database) -> None:
    agents = [
        {
            "slug": "rajesh-deshmukh-pune",
            "name": "Rajesh Deshmukh",
            "title": "Senior Land Title & NA Conversion Advisor",
            "state": "Maharashtra",
            "city": "Pune",
            "specialties": ["NA Approved Plots", "7/12 Utara Audit", "PMRDA Zoning", "Farmhouse Land"],
            "languages": ["Marathi", "Hindi", "English"],
            "experience_years": 12,
            "verified_deals": 148,
            "rating": 4.9,
            "rera_reg": "MahaRERA A52100028419",
            "phone": "+91 98220 41109",
            "email": "rajesh@bhoomimitra.in",
            "bio": "Helps families and NRI buyers verify 7/12 extracts, Ferfar mutation entries, and PMRDA/Collector NA approvals across Pune, Mulshi, and Karjat corridors.",
            "consultation_fee_inr": 0,
            "avatar_initials": "RD",
        },
        {
            "slug": "meera-nair-bengaluru",
            "name": "Meera Nair",
            "title": "North Bengaluru & BMRDA Land Specialist",
            "state": "Karnataka",
            "city": "Bengaluru",
            "specialties": ["Residential Plots", "A-Khata & E-Khata", "RTC / Pahani Check", "Airport Corridor"],
            "languages": ["Kannada", "English", "Malayalam", "Hindi"],
            "experience_years": 10,
            "verified_deals": 126,
            "rating": 4.9,
            "rera_reg": "PRM/KA/RERA/1251/309/AG/210412",
            "phone": "+91 98451 77234",
            "email": "meera@bhoomimitra.in",
            "bio": "Specializes in clear-title BMRDA & BIAAPA approved plots around Devanahalli, Doddaballapura, and Sarjapur with end-to-end DC conversion and EC verification.",
            "consultation_fee_inr": 0,
            "avatar_initials": "MN",
        },
        {
            "slug": "vikram-reddy-hyderabad",
            "name": "Vikram Reddy",
            "title": "HMDA & DTCP Plot Investment Advisor",
            "state": "Telangana",
            "city": "Hyderabad",
            "specialties": ["HMDA Layouts", "Agricultural Land", "Bhu Bharati / Dharani", "ORR Growth Corridors"],
            "languages": ["Telugu", "English", "Hindi"],
            "experience_years": 9,
            "verified_deals": 114,
            "rating": 4.8,
            "rera_reg": "TSRERA A02400003198",
            "phone": "+91 90004 51822",
            "email": "vikram@bhoomimitra.in",
            "bio": "Guides first-time plot buyers on HMDA layout legality, LRS status, FTL/buffer zone checks, and high-growth investment pockets along Shadnagar and Yadadri.",
            "consultation_fee_inr": 0,
            "avatar_initials": "VR",
        },
        {
            "slug": "karthik-subramanian-chennai",
            "name": "Karthik Subramanian",
            "title": "DTCP & CMDA Land Due-Diligence Consultant",
            "state": "Tamil Nadu",
            "city": "Chennai",
            "specialties": ["DTCP Approved Plots", "Patta & Chitta Audit", "ECR / OMR Corridor", "Commercial Land"],
            "languages": ["Tamil", "English"],
            "experience_years": 11,
            "verified_deals": 132,
            "rating": 4.8,
            "rera_reg": "TN/Agent/0419/2021",
            "phone": "+91 98409 62310",
            "email": "karthik@bhoomimitra.in",
            "bio": "Focuses on Patta, FMB sketch verification, 30-year TNREGINET Encumbrance checks, and flood-elevation screening across OMR, Oragadam, and ECR.",
            "consultation_fee_inr": 0,
            "avatar_initials": "KS",
        },
        {
            "slug": "priya-patel-ahmedabad",
            "name": "Priya Patel",
            "title": "NA Plot & Industrial Corridor Strategist",
            "state": "Gujarat",
            "city": "Ahmedabad",
            "specialties": ["NA Approved Plots", "TP Scheme Plots", "7/12 & 8A Checks", "Dholera SIR"],
            "languages": ["Gujarati", "Hindi", "English"],
            "experience_years": 8,
            "verified_deals": 95,
            "rating": 4.7,
            "rera_reg": "AG/GJ/AHMEDABAD/AUDA/AA00912",
            "phone": "+91 98250 33901",
            "email": "priya@bhoomimitra.in",
            "bio": "Advises buyers on AUDA Town Planning (TP) final plots, AnyROR 7/12 verification, and Sanand-Dholera residential & commercial land parcels.",
            "consultation_fee_inr": 0,
            "avatar_initials": "PP",
        },
        {
            "slug": "ananya-sharma-noida",
            "name": "Ananya Sharma",
            "title": "YEIDA & NCR Land Advisory Specialist",
            "state": "Uttar Pradesh",
            "city": "Noida",
            "specialties": ["Residential Plots", "YEIDA / Authority Plots", "Khatauni Verification", "Commercial Land"],
            "languages": ["Hindi", "English"],
            "experience_years": 7,
            "verified_deals": 88,
            "rating": 4.8,
            "rera_reg": "UPRERAAGT19482",
            "phone": "+91 98112 88450",
            "email": "ananya@bhoomimitra.in",
            "bio": "Helps NCR homebuilders and investors evaluate YEIDA sector plots near Jewar Airport, verify Bhulekh Khatauni records, and avoid unauthorized colonies.",
            "consultation_fee_inr": 0,
            "avatar_initials": "AS",
        },
    ]

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with database.connection() as conn:
        agent_ids: dict[str, int] = {}
        for a in agents:
            cur = conn.execute(
                """
                INSERT INTO agents (
                    slug, name, title, state, city, specialties_json,
                    languages_json, experience_years, verified_deals, rating,
                    rera_reg, phone, email, bio, consultation_fee_inr,
                    avatar_initials, verified
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    a["slug"],
                    a["name"],
                    a["title"],
                    a["state"],
                    a["city"],
                    json.dumps(a["specialties"]),
                    json.dumps(a["languages"]),
                    a["experience_years"],
                    a["verified_deals"],
                    a["rating"],
                    a["rera_reg"],
                    a["phone"],
                    a["email"],
                    a["bio"],
                    a["consultation_fee_inr"],
                    a["avatar_initials"],
                ),
            )
            agent_ids[a["slug"]] = int(cur.lastrowid)

        plots = [
            {
                "slug": "greenridge-na-plots-hinjewadi-annexe",
                "title": "GreenRidge Collector-NA Corner Plot — Hinjewadi Phase 3 Annexe",
                "state": "Maharashtra",
                "city": "Pune",
                "locality": "Marunji–Maan Corridor",
                "land_type": "NA Approved Plot",
                "area_sqft": 2178.0,
                "area_display": "2,178 sq.ft (2 Guntha)",
                "price_inr": 6800000,
                "rera_id": "MahaRERA P52100051290",
                "title_status": "Clear Freehold Title • Collector NA Order + 30-Yr EC",
                "legal_docs": [
                    "Clear 7/12 Utara & 8A Extract Verified",
                    "PMRDA Sanctioned Layout & Final NA Order",
                    "30-Year Search & Title Certificate (Advocate Signed)",
                    "Zero Encumbrance & Demarcated Survey Map (Mojani)",
                ],
                "zoning": "Residential (R-Zone, FSI 1.1+)",
                "road_width_ft": 40,
                "water_source": "MIDC Pipeline + Overhead Tank",
                "electricity": "Underground MSEDCL 3-Phase",
                "highlights": [
                    "12 mins to Hinjewadi IT Park Phase 3",
                    "East-facing corner plot with 40 ft concrete road",
                    "Bank loan pre-approved by SBI & HDFC",
                ],
                "description": "Ready-for-construction Collector NA residential plot inside a gated layout with concrete internal roads, stormwater drainage, and clear PMRDA sanctions. Ideal for custom villa construction or 5-year appreciation.",
                "verified_score": 97,
                "agent_slug": "rajesh-deshmukh-pune",
                "is_featured": 1,
                "accent_theme": "emerald",
            },
            {
                "slug": "devanahalli-biaapa-aero-meadows",
                "title": "AeroMeadows BIAAPA Approved Villa Plot — Devanahalli",
                "state": "Karnataka",
                "city": "Bengaluru",
                "locality": "IVC Road, Devanahalli",
                "land_type": "Residential Plot",
                "area_sqft": 1500.0,
                "area_display": "1,500 sq.ft (30x50 ft)",
                "price_inr": 7200000,
                "rera_id": "PRM/KA/RERA/1250/303/PR/230819",
                "title_status": "A-Khata & E-Khata Ready • DC Converted",
                "legal_docs": [
                    "BIAAPA Final Release Order Verified",
                    "DC Conversion & 30-Year Mother Deed Chain",
                    "Form 9 & 11B / E-Khata Ready for Registration",
                    "Zero PTCL / Inam / Forest Buffer Overlap",
                ],
                "zoning": "Residential Yellow Zone (BIAAPA Master Plan)",
                "road_width_ft": 40,
                "water_source": "Dual Borewell + Rainwater Harvesting Pit",
                "electricity": "BESCOM Underground Cabling",
                "highlights": [
                    "15 mins from Kempegowda International Airport",
                    "Adjacent to upcoming Satellite Town Ring Road (STRR)",
                    "Complete mother-deed legal docket available for download",
                ],
                "description": "Prime 30x50 East-facing residential plot along IVC Road with A-Khata eligibility, underground utilities, and full BIAAPA release order. Independently vetted for zero lake-buffer or PTCL disputes.",
                "verified_score": 96,
                "agent_slug": "meera-nair-bengaluru",
                "is_featured": 1,
                "accent_theme": "teal",
            },
            {
                "slug": "shadnagar-hmda-golden-oaks",
                "title": "Golden Oaks HMDA Final-Layout Plot — Shadnagar NH-44",
                "state": "Telangana",
                "city": "Hyderabad",
                "locality": "Shadnagar, Bangalore Highway",
                "land_type": "Residential Plot",
                "area_sqft": 2403.0,
                "area_display": "267 sq.yd (2,403 sq.ft)",
                "price_inr": 4400000,
                "rera_id": "TSRERA P02400006821",
                "title_status": "HMDA Final LP • Clear Passbook & Link Docs",
                "legal_docs": [
                    "HMDA Final Layout Permit (LP) Verified",
                    "30-Year Telangana EC & Link Document Chain",
                    "Verified Outside FTL & Nala Buffer Zones",
                    "100% Clear NALA (Non-Agricultural Land Assessment)",
                ],
                "zoning": "HMDA Residential Conservation-Free Zone",
                "road_width_ft": 40,
                "water_source": "Mission Bhagiratha + Overhead Tank",
                "electricity": "TSSPDCL Transformer & Streetlights",
                "highlights": [
                    "5 mins off NH-44 & proposed Regional Ring Road (RRR)",
                    "Entry-level ticket size with strong IT/logistics spillover",
                    "Zero FTL or prohibited-list (Sec 22A) flags",
                ],
                "description": "High-growth HMDA-approved residential plot in Shadnagar with clear link documents, blacktop roads, avenue plantation, and verified distance from waterbody FTL buffers.",
                "verified_score": 95,
                "agent_slug": "vikram-reddy-hyderabad",
                "is_featured": 1,
                "accent_theme": "amber",
            },
            {
                "slug": "karjat-sahyadri-organic-farmhouse-land",
                "title": "Sahyadri Valley Riverside Farmhouse & Orchard Land — Karjat",
                "state": "Maharashtra",
                "city": "Raigad",
                "locality": "Karjat–Neral Belt",
                "land_type": "Farmhouse Land",
                "area_sqft": 21780.0,
                "area_display": "0.5 Acre (20 Guntha)",
                "price_inr": 5500000,
                "rera_id": "Exempt (Agricultural Parcel — Collector Surveyed)",
                "title_status": "Clear 7/12 • Class-1 Occupancy • Non-Tribal Land",
                "legal_docs": [
                    "Class-1 Bhogvatadar (Freehold) 7/12 Extract",
                    "Verified Non-Tribal & Non-Forest (Eco-Sensitive Checked)",
                    "Government Mojani (Demarcation) Map Completed",
                    "Verified Farmer Eligibility Advisory Included",
                ],
                "zoning": "Agricultural / Green Zone (Farmhouse Permissible)",
                "road_width_ft": 24,
                "water_source": "High-Yield Borewell + Perennial Stream Access",
                "electricity": "MSEDCL Pole at Plot Boundary",
                "highlights": [
                    "90 mins from Mumbai via MTHL & Panvel Expressway",
                    "40 mature mango & coconut trees already planted",
                    "Clear access road recorded on village map",
                ],
                "description": "Scenic half-acre Class-1 agricultural parcel in Karjat with unobstructed Sahyadri hill views, verified village-map access road, and clear title chain free from tribal or forest restrictions.",
                "verified_score": 93,
                "agent_slug": "rajesh-deshmukh-pune",
                "is_featured": 0,
                "accent_theme": "emerald",
            },
            {
                "slug": "ecr-chennai-coastal-breeze-dtcp",
                "title": "Coastal Breeze DTCP & RERA Approved Plot — ECR Kovalam",
                "state": "Tamil Nadu",
                "city": "Chennai",
                "locality": "Kelambakkam–Kovalam Link, ECR",
                "land_type": "Residential Plot",
                "area_sqft": 1800.0,
                "area_display": "1,800 sq.ft (4.13 Cents)",
                "price_inr": 6300000,
                "rera_id": "TN/01/Layout/2914/2024",
                "title_status": "Individual Patta Ready • 30-Yr TNREGINET EC",
                "legal_docs": [
                    "DTCP Approved Layout & Local Body Gift Deed Verified",
                    "Computerized Patta, Chitta & FMB Sketch Matched",
                    "30-Year TNREGINET Encumbrance Certificate Clean",
                    "CRZ (Coastal Regulation Zone) Clearance Verified",
                ],
                "zoning": "Primary Residential (Outside CRZ-I/II)",
                "road_width_ft": 33,
                "water_source": "Sweet Ground Water at 35 ft",
                "electricity": "TANGEDCO EB Line Ready",
                "highlights": [
                    "10 mins from SIPCOT IT Park Siruseri",
                    "Elevated terrain — zero 2015/2023 flood-zone history",
                    "Individual subdivision Patta processed post-registration",
                ],
                "description": "Elevated DTCP & TNRERA-approved plot between OMR and ECR with verified FMB measurements, sweet groundwater, and clean 30-year encumbrance history.",
                "verified_score": 94,
                "agent_slug": "karthik-subramanian-chennai",
                "is_featured": 1,
                "accent_theme": "sky",
            },
            {
                "slug": "sanand-auda-tp-commercial-plot",
                "title": "Sanand Highway Frontage NA Commercial Plot — Ahmedabad West",
                "state": "Gujarat",
                "city": "Ahmedabad",
                "locality": "Sanand–Bavla Highway",
                "land_type": "Commercial Land",
                "area_sqft": 5400.0,
                "area_display": "600 sq.yd (5,400 sq.ft)",
                "price_inr": 13500000,
                "rera_id": "PR/GJ/AHMEDABAD/AUDA/CAA11204",
                "title_status": "Final TP Plot • NA Commercial Order",
                "legal_docs": [
                    "AUDA Final Town Planning (TP) Form-F Verified",
                    "Commercial Non-Agricultural (NA) Order Granted",
                    "AnyROR 7/12 & 8A Zero-Lien Record",
                    "Highway Access & Setback Compliance Checked",
                ],
                "zoning": "Commercial & Logistics Corridor (AUDA)",
                "road_width_ft": 60,
                "water_source": "AUDA Line + Borewell",
                "electricity": "UGVCL High-Tension Corridor",
                "highlights": [
                    "Direct 60 ft approach road off Sanand Industrial Belt",
                    "Ideal for showroom, warehouse, or mixed-use building",
                    "Clear Form-F TP deduction already completed",
                ],
                "description": "Ready-to-develop AUDA Final TP commercial plot near Sanand's automotive and semiconductor hub. All Town Planning deductions are settled with clean NA commercial permissions.",
                "verified_score": 95,
                "agent_slug": "priya-patel-ahmedabad",
                "is_featured": 0,
                "accent_theme": "indigo",
            },
            {
                "slug": "yeida-sector-18-authority-plot-jewar",
                "title": "YEIDA Sector 18 Authority Residential Plot — Near Jewar Airport",
                "state": "Uttar Pradesh",
                "city": "Greater Noida",
                "locality": "Yamuna Expressway, Sector 18",
                "land_type": "NA Approved Plot",
                "area_sqft": 3229.0,
                "area_display": "300 sq.m (3,229 sq.ft)",
                "price_inr": 21500000,
                "rera_id": "YEIDA Authority Allotted (Freehold Lease-Deed)",
                "title_status": "YEIDA Lease Deed Executed • Zero Dues NDC",
                "legal_docs": [
                    "YEIDA Allotment & Registered Lease Deed Verified",
                    "No-Dues Certificate (NDC) & Completion Timeline Checked",
                    "Transfer Memorandum (TM) Eligibility Confirmed",
                    "Physical Possession & Sector Road Ready",
                ],
                "zoning": "Authority Planned Residential Sector",
                "road_width_ft": 45,
                "water_source": "YEIDA Sector Water Supply",
                "electricity": "NPCL Underground Sector Grid",
                "highlights": [
                    "15 mins from Noida International Airport (Jewar)",
                    "100% Authority-planned sector with parks & wide roads",
                    "Verified zero farmer-compensation stay on pocket",
                ],
                "description": "Registered 300 sq.m YEIDA Authority residential plot in Sector 18 with executed lease deed, clear No-Dues status, and complete transfer-memorandum guidance.",
                "verified_score": 96,
                "agent_slug": "ananya-sharma-noida",
                "is_featured": 0,
                "accent_theme": "teal",
            },
            {
                "slug": "doddaballapura-fertile-agri-farmland",
                "title": "Nandi Foothills Red-Soil Managed Agricultural Land — Doddaballapura",
                "state": "Karnataka",
                "city": "Bengaluru",
                "locality": "Nandi Hills–Doddaballapura Road",
                "land_type": "Agricultural Land",
                "area_sqft": 43560.0,
                "area_display": "1 Acre (40 Guntha / 43,560 sq.ft)",
                "price_inr": 8900000,
                "rera_id": "Exempt (Agricultural Parcel — Bhoomi RTC Verified)",
                "title_status": "Clear Pahani / RTC • Mutation (MR) Up-to-Date",
                "legal_docs": [
                    "Bhoomi RTC (Pahani) & Mutation Register Verified",
                    "11E Survey Sketch & Akarbandh Area Matched",
                    "30-Year Encumbrance & Family Tree (Vamshavruksha) Checked",
                    "Karnataka Land Reforms (Amended) Open to Non-Farmers",
                ],
                "zoning": "Agricultural Green Belt (Fertile Red Loam)",
                "road_width_ft": 30,
                "water_source": "2 Borewells + Drip Irrigation Installed",
                "electricity": "BESCOM Agricultural Feeder + Solar Backup",
                "highlights": [
                    "Open to all Indian citizens (no farmer certificate required in Karnataka)",
                    "Fenced boundary with drip irrigation & caretaker cottage",
                    "45 mins from Hebbal via NH-44",
                ],
                "description": "One-acre fertile red-soil parcel near Nandi foothills with verified Bhoomi RTC, 11E survey sketch, and complete family-tree clearance so buyers avoid future heirship claims.",
                "verified_score": 92,
                "agent_slug": "meera-nair-bengaluru",
                "is_featured": 0,
                "accent_theme": "amber",
            },
        ]

        for p in plots:
            price_per_sqft = int(round(p["price_inr"] / p["area_sqft"]))
            lat, lng = SEEDED_PLOT_COORDS.get(p["slug"], (20.5937, 78.9629))
            meta = SEEDED_PLOT_ENRICHMENT.get(p["slug"], {})
            conn.execute(
                """
                INSERT INTO land_plots (
                    slug, title, state, city, locality, land_type,
                    area_sqft, area_display, price_inr, price_per_sqft,
                    rera_id, title_status, legal_docs_json, zoning,
                    road_width_ft, water_source, electricity, highlights_json,
                    description, verified_score, agent_id, is_featured,
                    accent_theme, latitude, longitude,
                    facing, is_corner, is_gated, boundary_wall,
                    possession_status, seller_type, bank_approved,
                    locality_avg_sqft, landmarks_json, locality_ratings_json, price_trend_json,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["slug"],
                    p["title"],
                    p["state"],
                    p["city"],
                    p["locality"],
                    p["land_type"],
                    p["area_sqft"],
                    p["area_display"],
                    p["price_inr"],
                    price_per_sqft,
                    p["rera_id"],
                    p["title_status"],
                    json.dumps(p["legal_docs"]),
                    p["zoning"],
                    p["road_width_ft"],
                    p["water_source"],
                    p["electricity"],
                    json.dumps(p["highlights"]),
                    p["description"],
                    p["verified_score"],
                    agent_ids[p["agent_slug"]],
                    p["is_featured"],
                    p["accent_theme"],
                    lat,
                    lng,
                    meta.get("facing", "East"),
                    meta.get("is_corner", 0),
                    meta.get("is_gated", 1),
                    meta.get("boundary_wall", 1),
                    meta.get("possession_status", "Ready for Construction"),
                    meta.get("seller_type", "RERA Developer"),
                    meta.get("bank_approved", 1),
                    meta.get("locality_avg_sqft", price_per_sqft),
                    json.dumps(meta.get("landmarks", [])),
                    json.dumps(meta.get("locality_ratings", {})),
                    json.dumps(meta.get("price_trend", [])),
                    now_iso,
                ),
            )

        guides = [
            {
                "slug": "state-land-records-7-12-patta-rtc",
                "title": "7/12 Utara, RTC/Pahani, Patta & Khatauni: Reading Land Records",
                "category": "Legal Verification",
                "state_scope": "Pan-India",
                "read_minutes": 6,
                "summary": "Every Indian state names its primary Record of Rights (RoR) differently. Learn which portal to check and what fields prove genuine ownership.",
                "key_points": [
                    "Maharashtra & Gujarat: Check 7/12 Utara (Satbara) and 8A on Mahabhumi / AnyROR; verify 'Other Rights' (Itar Hakka) for bank loans or court stays.",
                    "Karnataka: Inspect Bhoomi RTC (Pahani), Mutation Register (MR), and Akarbandh to confirm exact survey extent.",
                    "Tamil Nadu: Cross-check Patta, Chitta, A-Register, and FMB (Field Measurement Book) sketch on eservices.tn.gov.in.",
                    "Telangana & UP: Verify Bhu Bharati/Dharani passbooks in Telangana and UP Bhulekh Khatauni before paying any token advance.",
                ],
                "red_flags": [
                    "Occupancy Class-2 / Inam / Tribal land without collector permission.",
                    "Mismatch between physical boundary area and Record of Rights area.",
                    "Pending mutation (Ferfar / MR) still showing the previous deceased owner.",
                ],
            },
            {
                "slug": "encumbrance-certificate-30-year-chain",
                "title": "30-Year Encumbrance Certificate (EC) & Mother Deed Audit",
                "category": "Title Due-Diligence",
                "state_scope": "Pan-India",
                "read_minutes": 5,
                "summary": "An EC proves whether a plot has any registered mortgages, liens, or previous sales. Always pair it with a 30-year unbroken chain of title deeds.",
                "key_points": [
                    "Pull Form 15 (transactions) or Form 16 (Nil Encumbrance) for at least 30 years from the Sub-Registrar portal.",
                    "Trace the Mother Deed forward chronologically through every Sale Deed, Gift Deed, Partition Deed, or Will.",
                    "For ancestral land, collect a Family Tree (Vamshavruksha) and signed release deeds from all legal heirs.",
                ],
                "red_flags": [
                    "Gaps of several years in the chain of sale deeds.",
                    "An old equitable mortgage or bank loan not formally closed with a Release Deed.",
                    "Power of Attorney (GPA) sales where the principal owner is unreachable or deceased.",
                ],
            },
            {
                "slug": "na-conversion-zoning-rera-approvals",
                "title": "NA Conversion, Zoning & RERA/DTCP/HMDA Approvals Explained",
                "category": "Approvals & Zoning",
                "state_scope": "Pan-India",
                "read_minutes": 7,
                "summary": "Buying agricultural land expecting to build a home can lead to demolition or loan rejection unless proper Non-Agricultural (NA) and layout sanctions exist.",
                "key_points": [
                    "Confirm the parcel falls in a permissible Residential/Yellow Zone in the city's Master Plan (CDP/DP).",
                    "Ensure Collector NA / DC Conversion / NALA order is granted before layout development.",
                    "For plotted developments >500 sq.m or >8 plots, verify RERA registration and local planning approval (PMRDA, BMRDA, BIAAPA, HMDA, DTCP, AUDA).",
                ],
                "red_flags": [
                    "'Gunthewari' or 'Gram Panchayat' informal layouts marketed as residential plots without town-planning sanction.",
                    "Plots inside lake Full Tank Level (FTL), green belt, forest buffer, or proposed road-widening corridors.",
                ],
            },
            {
                "slug": "site-survey-access-road-checklist",
                "title": "Physical Site Inspection: Survey Demarcation, Road Access & Water",
                "category": "Site Inspection",
                "state_scope": "Pan-India",
                "read_minutes": 4,
                "summary": "Clean paperwork alone isn't enough — always verify the physical parcel matches the government survey sketch and has legal road frontage.",
                "key_points": [
                    "Commission a government or licensed surveyor demarcation (Mojani / 11E / FMB measurement) with boundary stones.",
                    "Verify the approach road is a public road or legally gifted/recorded easement — never rely on verbal neighbor permission.",
                    "Check monsoon drainage, flood history, groundwater depth, and nearest electricity transformer.",
                ],
                "red_flags": [
                    "Landlocked parcel where access passes through a private neighbor's survey number.",
                    "High-tension power lines passing directly overhead (reduces buildable footprint).",
                ],
            },
        ]

        for g in guides:
            conn.execute(
                """
                INSERT INTO buyer_guides (
                    slug, title, category, state_scope, read_minutes,
                    summary, key_points_json, red_flags_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    g["slug"],
                    g["title"],
                    g["category"],
                    g["state_scope"],
                    g["read_minutes"],
                    g["summary"],
                    json.dumps(g["key_points"]),
                    json.dumps(g["red_flags"]),
                ),
            )

        conn.execute(
            """
            INSERT INTO consultations (
                buyer_name, buyer_phone, buyer_email, preferred_city,
                budget_range, land_type, message, agent_id, plot_id,
                status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Siddharth Kulkarni",
                "+91 98231 54012",
                "siddharth.k@example.com",
                "Pune",
                "₹50L - ₹80L",
                "NA Approved Plot",
                "Looking for a 2,000+ sq.ft Collector NA plot near Hinjewadi with SBI loan eligibility. Would like to inspect the 7/12 & search report.",
                agent_ids["rajesh-deshmukh-pune"],
                1,
                "Scheduled",
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT INTO consultations (
                buyer_name, buyer_phone, buyer_email, preferred_city,
                budget_range, land_type, message, agent_id, plot_id,
                status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Divya Krishnan",
                "+91 99002 61844",
                "divya.krishnan@example.com",
                "Bengaluru",
                "₹60L - ₹90L",
                "Residential Plot",
                "Interested in AeroMeadows Devanahalli. Need help verifying BIAAPA release order and E-Khata readiness before booking a site visit.",
                agent_ids["meera-nair-bengaluru"],
                2,
                "New",
                now_iso,
            ),
        )
