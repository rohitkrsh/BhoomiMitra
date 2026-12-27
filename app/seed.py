from __future__ import annotations

import json
from datetime import datetime, timezone

from app.database import Database, SEEDED_PLOT_COORDS, SEEDED_PLOT_ENRICHMENT
from app.services.auth import hash_password


def seed_database(database: Database) -> None:
    """Populate initial Bihar & Gaya land advisors, verified plots, guides, and demo users."""
    database.init_schema()

    if database.count_agents() == 0:
        _seed_core_inventory(database)

    _seed_demo_users(database)


def _seed_demo_users(database: Database) -> None:
    """Idempotently seed demo Buyer and Land Advisor accounts for quick role testing."""
    if not database.get_user_by_email("buyer@bhoomimitra.in"):
        buyer = database.create_user(
            name="Rohan Kumar",
            email="buyer@bhoomimitra.in",
            phone="+91 94312 44510",
            password_hash=hash_password("buyer123"),
            role="buyer",
        )
        plots = database.list_plots(featured_only=True)
        if plots:
            database.toggle_saved_plot(int(buyer["id"]), int(plots[0]["id"]))

    rajeshwar = database.get_agent_by_slug("rajeshwar-sinha-gaya")
    if rajeshwar and not database.get_user_by_email("rajeshwar@bhoomimitra.in"):
        database.create_user(
            name="Rajeshwar Prasad Sinha",
            email="rajeshwar@bhoomimitra.in",
            phone=str(rajeshwar["phone"]),
            password_hash=hash_password("advisor123"),
            role="agent",
            agent_id=int(rajeshwar["id"]),
        )

    priya = database.get_agent_by_slug("priya-verma-bodhgaya")
    if priya and not database.get_user_by_email("priya@bhoomimitra.in"):
        database.create_user(
            name="Priya Kumari Verma",
            email="priya@bhoomimitra.in",
            phone=str(priya["phone"]),
            password_hash=hash_password("advisor123"),
            role="agent",
            agent_id=int(priya["id"]),
        )


def _seed_core_inventory(database: Database) -> None:
    advisors = [
        {
            "slug": "rajeshwar-sinha-gaya",
            "name": "Rajeshwar Prasad Sinha",
            "title": "Senior Gaya Land Title & Jamabandi Advisor",
            "state": "Bihar",
            "city": "Gaya",
            "specialties": ["Jamabandi & Khatiyan Audit", "Gaya Residential Plots", "Dakhil-Kharij", "30-Yr Registry EC"],
            "languages": ["Hindi", "Magahi", "English"],
            "experience_years": 14,
            "verified_deals": 162,
            "rating": 4.9,
            "rera_reg": "BRERA/A/GAYA/00142/2023",
            "phone": "+91 94312 41109",
            "email": "rajeshwar@bhoomimitra.in",
            "bio": "Specializes in verifying Bihar Bhumi Jamabandi Register-II, CS/RS Khatiyan, non-Gair Mazarua status, and Kewala chains across Gaya Town, Chandauti, and Cherki Road.",
            "consultation_fee_inr": 0,
            "avatar_initials": "RS",
        },
        {
            "slug": "priya-verma-bodhgaya",
            "name": "Priya Kumari Verma",
            "title": "Bodh Gaya & Airport Corridor Land Advisor",
            "state": "Bihar",
            "city": "Bodh Gaya",
            "specialties": ["Bodh Gaya Plots", "Airport Corridor", "Bihar RERA Layouts", "Farmhouse & Retreat Land"],
            "languages": ["Hindi", "Magahi", "English"],
            "experience_years": 9,
            "verified_deals": 114,
            "rating": 4.9,
            "rera_reg": "BRERA/A/GAYA/00218/2024",
            "phone": "+91 99340 77234",
            "email": "priya@bhoomimitra.in",
            "bio": "Advises families, doctors, and NRI buyers on clear-title plots along Domuhan, Magadh University Road, Gaya Airport, and Sujata green belt.",
            "consultation_fee_inr": 0,
            "avatar_initials": "PV",
        },
        {
            "slug": "santosh-singh-manpur",
            "name": "Santosh Kumar Singh",
            "title": "Manpur, Tekari & Gaya Bypass Specialist",
            "state": "Bihar",
            "city": "Gaya",
            "specialties": ["Affordable Residential Plots", "Amin Boundary Survey", "LPC & Mutation", "Bank Loan Plots"],
            "languages": ["Hindi", "Magahi"],
            "experience_years": 11,
            "verified_deals": 128,
            "rating": 4.8,
            "rera_reg": "BRERA/A/GAYA/00189/2023",
            "phone": "+91 94314 88321",
            "email": "santosh@bhoomimitra.in",
            "bio": "Helps first-time Gaya homebuyers verify physical Amin plot measurements, approach road width, and fast online Dakhil-Kharij across Manpur and Chandauti.",
            "consultation_fee_inr": 0,
            "avatar_initials": "SS",
        },
        {
            "slug": "amitabh-ranjan-dobhi",
            "name": "Amitabh Ranjan",
            "title": "Dobhi NH-19 & Industrial Corridor Advisor",
            "state": "Bihar",
            "city": "Dobhi",
            "specialties": ["Commercial Highway Land", "IMC Gaya / Dobhi Belt", "Warehousing Plots", "Land Conversion"],
            "languages": ["Hindi", "English", "Magahi"],
            "experience_years": 12,
            "verified_deals": 89,
            "rating": 4.8,
            "rera_reg": "BRERA/A/GAYA/00251/2024",
            "phone": "+91 98350 61209",
            "email": "amitabh@bhoomimitra.in",
            "bio": "Guides commercial investors along NH-19 GT Road, Dobhi IMC industrial cluster, and Amas–Darbhanga Expressway junction with zero-acquisition-risk checks.",
            "consultation_fee_inr": 0,
            "avatar_initials": "AR",
        },
        {
            "slug": "neha-shrivastava-patna",
            "name": "Neha Shrivastava",
            "title": "Patna–Bihta & Greater Patna RERA Advisor",
            "state": "Bihar",
            "city": "Patna",
            "specialties": ["Bihta Airport Belt", "Bihar RERA Townships", "Bank Approved Plots", "NRI Advisory"],
            "languages": ["Hindi", "English", "Bhojpuri"],
            "experience_years": 10,
            "verified_deals": 135,
            "rating": 4.9,
            "rera_reg": "BRERA/A/PATNA/00304/2023",
            "phone": "+91 93341 90452",
            "email": "neha@bhoomimitra.in",
            "bio": "Specializes in Bihar RERA-approved plotted developments around Bihta, IIT Patna, and Danapur elevated corridor with end-to-end registry support.",
            "consultation_fee_inr": 0,
            "avatar_initials": "NS",
        },
        {
            "slug": "vikash-mahto-rajgir",
            "name": "Vikash Kumar Mahto",
            "title": "Rajgir–Nalanda Eco & Farmhouse Land Advisor",
            "state": "Bihar",
            "city": "Rajgir",
            "specialties": ["Rajgir Investment Plots", "Farmhouse Land", "Nalanda University Belt", "Khatiyan Verification"],
            "languages": ["Hindi", "Magahi", "English"],
            "experience_years": 8,
            "verified_deals": 74,
            "rating": 4.7,
            "rera_reg": "BRERA/A/NALANDA/00112/2024",
            "phone": "+91 99552 30118",
            "email": "vikash@bhoomimitra.in",
            "bio": "Advises resort, homestay, and second-home buyers along Rajgir–Nalanda University Road with forest-boundary and clear Raiyati Khatiyan audits.",
            "consultation_fee_inr": 0,
            "avatar_initials": "VM",
        },
    ]

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with database.connection() as conn:
        advisor_ids: dict[str, int] = {}
        for a in advisors:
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
            advisor_ids[a["slug"]] = int(cur.lastrowid)

        plots = [
            {
                "slug": "bodh-gaya-domuhan-residential-plots",
                "title": "Bodhi Enclave RERA Corner Plot — Domuhan, Bodh Gaya Road",
                "state": "Bihar",
                "city": "Bodh Gaya",
                "locality": "Domuhan–Magadh University Road",
                "land_type": "Residential Plot",
                "area_sqft": 3403.0,
                "area_display": "2.5 Katha (7.81 Decimal / 3,403 sq.ft)",
                "price_inr": 4800000,
                "rera_id": "BRERAP00412-1/2024",
                "title_status": "Clear Raiyati Title • Online Jamabandi & LPC Ready",
                "legal_docs": [
                    "Bihar Bhumi Jamabandi Register-II & 2025–26 Lagan Receipt Verified",
                    "30-Year Gaya Sub-Registrar Nil Encumbrance Certificate (EC)",
                    "Bihar RERA Sanctioned Plotted Layout & 30 ft PCC Road",
                    "Certified Non-Gair Mazarua / Non-Bhoodan Khatiyan Extract",
                ],
                "zoning": "Residential (Nagar Parishad Bodh Gaya)",
                "road_width_ft": 30,
                "water_source": "Submersible Borewell + Overhead Tank",
                "electricity": "SBPDCL 3-Phase Pole Line Ready",
                "highlights": [
                    "East-facing corner plot 1.2 km from NH-22 four-lane",
                    "5 mins to Magadh University & 12 mins to Gaya Airport",
                    "SBI & PNB plot loan eligible with instant registry & mutation",
                ],
                "description": "Flagship clear-title residential corner plot in the high-demand Domuhan–Bodh Gaya belt. Complete 30-year Kewala chain, updated online Jamabandi, and physical Amin boundary demarcation completed.",
                "verified_score": 96,
                "agent_slug": "priya-verma-bodhgaya",
                "is_featured": 1,
                "accent_theme": "emerald",
            },
            {
                "slug": "gaya-airport-cherki-road-plots",
                "title": "Airport Vista Gated Residential Plot — Cherki Road, Gaya",
                "state": "Bihar",
                "city": "Gaya",
                "locality": "Gaya Airport–Cherki Road",
                "land_type": "Residential Plot",
                "area_sqft": 2042.0,
                "area_display": "1.5 Katha (4.69 Decimal / 2,042 sq.ft)",
                "price_inr": 2650000,
                "rera_id": "BRERAP00518-2/2024",
                "title_status": "Clear Raiyati Title • Updated Dakhil-Kharij",
                "legal_docs": [
                    "Online Jamabandi Register-II & Up-to-Date Rent Receipt",
                    "30-Year Gaya Registry Office Encumbrance Search",
                    "Bihar RERA Approved Gated Layout with Drainage",
                    "Government Amin Demarcated Map & Road Gift Deed",
                ],
                "zoning": "Residential (Gaya Planning Area)",
                "road_width_ft": 25,
                "water_source": "Layout Borewell + Sweet Groundwater at 65 ft",
                "electricity": "SBPDCL Line & Street Lights Installed",
                "highlights": [
                    "Just 3.2 km from Gaya International Airport & 11 mins to IIM Bodh Gaya",
                    "Gated layout with full perimeter boundary wall & 25 ft concrete road",
                    "Ideal for doctors, defence families, and independent duplex homes",
                ],
                "description": "Well-planned East-facing residential plot minutes from Gaya Airport and IIM Bodh Gaya. Verified Raiyati land with spotless revenue records and smooth online mutation readiness.",
                "verified_score": 95,
                "agent_slug": "rajeshwar-sinha-gaya",
                "is_featured": 1,
                "accent_theme": "teal",
            },
            {
                "slug": "chandauti-tekari-road-corner-plot",
                "title": "Magadh Heights Corner Plot — Chandauti, Tekari Road, Gaya",
                "state": "Bihar",
                "city": "Gaya",
                "locality": "Chandauti–Tekari Road",
                "land_type": "NA Approved Plot",
                "area_sqft": 2722.5,
                "area_display": "2 Katha (6.25 Decimal / 2,722 sq.ft)",
                "price_inr": 4300000,
                "rera_id": "Direct Owner • Gaya Municipal Zone",
                "title_status": "Freehold Raiyati • Fresh LPC & 30-Yr Kewala Chain",
                "legal_docs": [
                    "Verified RS Khatiyan & Continuous Online Jamabandi",
                    "Fresh Circle Officer (CO) Land Possession Certificate (LPC)",
                    "30-Year Nil Encumbrance Certificate from Gaya Registry",
                    "Direct Owner Sale — No GPA / No Undivided Share",
                ],
                "zoning": "Urban Residential (Gaya Municipal Belt)",
                "road_width_ft": 25,
                "water_source": "Municipal Pipeline + Borewell",
                "electricity": "Existing SBPDCL Residential Connection",
                "highlights": [
                    "North-East dual-road corner plot in an inhabited family colony",
                    "10 mins to ANMMCH Hospital & 12 mins to Gaya Railway Junction",
                    "Immediate boundary wall & ready for house map sanction",
                ],
                "description": "Rare 2-Katha North-East corner plot inside a well-developed Chandauti residential locality near CUSB and Gaya Junction. Direct single-family Raiyati ownership with complete linked Kewalas.",
                "verified_score": 94,
                "agent_slug": "rajeshwar-sinha-gaya",
                "is_featured": 1,
                "accent_theme": "amber",
            },
            {
                "slug": "manpur-buniyadganj-gated-plots",
                "title": "Falgu Greens Budget Plot — Manpur–Buniyadganj Bypass, Gaya",
                "state": "Bihar",
                "city": "Gaya",
                "locality": "Manpur–Gaya–Nawada Bypass",
                "land_type": "Residential Plot",
                "area_sqft": 1701.5,
                "area_display": "1.25 Katha (3.91 Decimal / 1,701 sq.ft)",
                "price_inr": 1950000,
                "rera_id": "BRERAP00602-1/2025",
                "title_status": "Clear Raiyati Title • Online Lagan Verified",
                "legal_docs": [
                    "Bihar Bhumi Jamabandi & Updated Lagan Receipt",
                    "30-Year Gaya Sub-Registrar EC — Zero Bank Lien",
                    "Amin Survey Map with Plot Corner Pillars Installed",
                    "22 ft Paved Approach Road Connected to Gaya–Nawada NH",
                ],
                "zoning": "Residential Expansion Belt (Manpur)",
                "road_width_ft": 22,
                "water_source": "Borewell Water Table at 55 ft",
                "electricity": "SBPDCL Pole & Transformer Operational",
                "highlights": [
                    "Best-value verified plot under ₹20 Lakh in Gaya district",
                    "1.5 km from Gaya–Nawada four-lane & 7 mins to Falgu Bridge",
                    "Bank loan eligible with guided Gaya Registry & Dakhil-Kharij support",
                ],
                "description": "Smart, affordable residential plot tailored for Gaya families building their own home. Verified outside flood/riverbed zones with clear Raiyati title and boundary pillars.",
                "verified_score": 92,
                "agent_slug": "santosh-singh-manpur",
                "is_featured": 1,
                "accent_theme": "sky",
            },
            {
                "slug": "dobhi-nh19-commercial-logistics-land",
                "title": "NH-19 IMC Corridor Commercial Land — Dobhi, Gaya",
                "state": "Bihar",
                "city": "Dobhi",
                "locality": "Dobhi GT Road / IMC Gaya Node",
                "land_type": "Commercial Land",
                "area_sqft": 4356.0,
                "area_display": "10 Decimal (3.2 Katha / 4,356 sq.ft)",
                "price_inr": 4500000,
                "rera_id": "Direct Commercial Raiyati • Outside NHAI ROW",
                "title_status": "Clear Freehold Commercial • LPC & Non-Acquisition Checked",
                "legal_docs": [
                    "Verified Raiyati Khatiyan & Jamabandi Register-II",
                    "Confirmed Outside NH-19 / IMC Compulsory Acquisition Map",
                    "30-Year Sherghati/Gaya Registry Nil EC",
                    "60 ft Direct Highway Link Frontage",
                ],
                "zoning": "Commercial / Logistics Corridor",
                "road_width_ft": 60,
                "water_source": "Industrial Borewell Feasible",
                "electricity": "11 kV HT Commercial Line Adjacent",
                "highlights": [
                    "600 m from NH-19 GT Road & 3.8 km from IMC Gaya Industrial Cluster",
                    "Strategic Amas–Darbhanga Expressway & Jharkhand border gateway",
                    "High-yield parcel for warehouse, EV charging hub, showroom, or hotel",
                ],
                "description": "Prime 10-Decimal highway-frontage commercial parcel at Dobhi, Gaya's fastest-growing industrial and logistics gateway next to the Amritsar–Kolkata Industrial Corridor (IMC Gaya).",
                "verified_score": 93,
                "agent_slug": "amitabh-ranjan-dobhi",
                "is_featured": 0,
                "accent_theme": "indigo",
            },
            {
                "slug": "bodh-gaya-sujata-farmhouse-orchard",
                "title": "Sujata Heritage Organic Farmhouse & Orchard — Bodh Gaya",
                "state": "Bihar",
                "city": "Bodh Gaya",
                "locality": "Sujata–Bakrour Green Belt",
                "land_type": "Farmhouse Land",
                "area_sqft": 10890.0,
                "area_display": "25 Decimal (8 Katha / 0.25 Acre)",
                "price_inr": 4200000,
                "rera_id": "Direct Raiyati Agri/Farmhouse • Fresh LPC",
                "title_status": "Clear Raiyati Khatiyan • Non-Gair Mazarua Certified",
                "legal_docs": [
                    "CS & RS Khatiyan Verified — 100% Raiyati Agricultural Tenure",
                    "Updated Bihar Bhumi Jamabandi & 2025–26 Lagan Paid",
                    "Fresh LPC & Non-Bhoodan / Non-Ceiling Certificate",
                    "30-Year Nil Encumbrance & Legal Approach Road Verified",
                ],
                "zoning": "Green Belt / Farmhouse & Eco-Retreat",
                "road_width_ft": 20,
                "water_source": "Active Submersible Borewell + Mango/Guava Orchard",
                "electricity": "Single & 3-Phase Rural Feeder Active",
                "highlights": [
                    "Peaceful quarter-acre walled orchard 1.9 km from Sujata Stupa",
                    "Ideal for wellness retreat, family farmhouse, or organic farming",
                    "Clear single-owner title with zero ancestral dispute",
                ],
                "description": "Lush 25-Decimal boundary-walled farmhouse parcel in Bodh Gaya's tranquil Bakrour–Sujata belt. Comes with mature fruit trees, working borewell, and clean Raiyati records.",
                "verified_score": 92,
                "agent_slug": "priya-verma-bodhgaya",
                "is_featured": 0,
                "accent_theme": "amber",
            },
            {
                "slug": "patna-bihta-airport-corridor-plots",
                "title": "Bihta AeroCity Bihar RERA Plot — IIT Patna Corridor",
                "state": "Bihar",
                "city": "Patna",
                "locality": "Bihta–Danapur Elevated Corridor",
                "land_type": "NA Approved Plot",
                "area_sqft": 2042.0,
                "area_display": "1.5 Katha (4.69 Decimal / 2,042 sq.ft)",
                "price_inr": 4950000,
                "rera_id": "BRERAP00289-4/2024",
                "title_status": "Bihar RERA Sanctioned • Instant Bank Loan",
                "legal_docs": [
                    "Bihar RERA Registered Plotted Project & Layout Map",
                    "Verified Jamabandi, Online Mutation & 30-Yr Patna EC",
                    "Non-Gair Mazarua / Non-Floodplain Elevation Verified",
                    "SBI, HDFC & ICICI Approved Township",
                ],
                "zoning": "Greater Patna Master Plan Residential",
                "road_width_ft": 30,
                "water_source": "Centralized Overhead Tank & Borewell",
                "electricity": "Underground Cabling & 24x7 Security Gate",
                "highlights": [
                    "4.2 km from IIT Patna & 5.1 km from upcoming Bihta Civil Airport",
                    "East-facing corner plot with 30 ft RCC road & park view",
                    "Top capital appreciation corridor in Bihar",
                ],
                "description": "High-growth Bihar RERA-registered residential plot in Greater Patna's Bihta Airport & IIT corridor. Ideal for Patna/Gaya families and NRIs seeking bank-approved gated plots.",
                "verified_score": 96,
                "agent_slug": "neha-shrivastava-patna",
                "is_featured": 0,
                "accent_theme": "emerald",
            },
            {
                "slug": "rajgir-nalanda-eco-villa-land",
                "title": "Nalanda Valley Eco-Villa Plot — Rajgir University Road",
                "state": "Bihar",
                "city": "Rajgir",
                "locality": "Rajgir–Nalanda University Road",
                "land_type": "Farmhouse Land",
                "area_sqft": 2178.0,
                "area_display": "5 Decimal (1.6 Katha / 2,178 sq.ft)",
                "price_inr": 2600000,
                "rera_id": "BRERAP00477-1/2024",
                "title_status": "Clear Raiyati Title • Forest Buffer Verified Clear",
                "legal_docs": [
                    "Verified Jamabandi Register-II & Online Rent Receipt",
                    "Forest Department & Eco-Zone Boundary Checked Clear",
                    "30-Year Biharsharif/Rajgir Registry Nil EC",
                    "25 ft Paved Road Access & Demarcated Boundary",
                ],
                "zoning": "Residential / Tourism Eco-Villa Zone",
                "road_width_ft": 25,
                "water_source": "Borewell & Clean Hill-Belt Aquifer",
                "electricity": "SBPDCL 3-Phase Pole Line Ready",
                "highlights": [
                    "3.6 km from Nalanda International University & 14 mins to Glass Bridge",
                    "Easy 1-hour drive from Gaya via NH-82 four-lane",
                    "Strong weekend homestay, resort & long-term land value upside",
                ],
                "description": "Scenic 5-Decimal North-East plot on Rajgir–Nalanda University Road, connecting cleanly to Gaya via NH-82. Verified outside forest reserve limits with clean Raiyati papers.",
                "verified_score": 93,
                "agent_slug": "vikash-mahto-rajgir",
                "is_featured": 0,
                "accent_theme": "teal",
            },
        ]

        for p in plots:
            price_per_sqft = int(round(p["price_inr"] / p["area_sqft"]))
            lat, lng = SEEDED_PLOT_COORDS.get(p["slug"], (24.7914, 85.0002))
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
                    advisor_ids[p["agent_slug"]],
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
                "slug": "bihar-bhumi-jamabandi-khatiyan-guide",
                "title": "Bihar Bhumi Portal: Verifying Jamabandi Register-II, Khatiyan & Online Lagan",
                "category": "Legal Verification",
                "state_scope": "Bihar (Gaya & All Districts)",
                "read_minutes": 5,
                "summary": "Before paying any advance (Bayana) in Gaya or Bihar, always cross-check the seller's live Jamabandi Register-II and Khatiyan online on biharbhumi.bihar.gov.in.",
                "key_points": [
                    "Match Mauza, Thana No., Khata No., Khesra (Plot) No., and exact Decimal/Acre area on Bihar Bhumi Register-II.",
                    "Confirm the seller's name appears as Raiyat and the latest annual Lagan (land rent) receipt is paid online.",
                    "Cross-check CS (Cadastral Survey) and RS (Revisional Survey) Khatiyan to confirm unbroken Raiyati ownership.",
                    "Ensure Jamabandi is not locked, disputed, or pending Parimarjan correction before registry.",
                ],
                "red_flags": [
                    "Seller's name is NOT in active Jamabandi Register-II (Bihar registration rules now mandate active Jamabandi in seller's name).",
                    "Area mismatch between Kewala (Sale Deed) and online Jamabandi record.",
                    "Pending Parimarjan or unverified ancestral succession without legal-heir consent.",
                ],
            },
            {
                "slug": "gaya-dakhil-kharij-lpc-ec-checklist",
                "title": "Dakhil-Kharij (Online Mutation), LPC & 30-Year Registry EC in Gaya",
                "category": "Registry & Mutation",
                "state_scope": "Gaya, Bodh Gaya & Bihar",
                "read_minutes": 6,
                "summary": "Buying land in Gaya isn't complete at the Registry Office alone. Understand how 30-year EC, Land Possession Certificate (LPC), and online Dakhil-Kharij protect your title.",
                "key_points": [
                    "Pull a 30-year Encumbrance Certificate (EC / Search Report) from the Gaya Collectorate / District Sub-Registrar Office to rule out double sale or mortgage.",
                    "Ask the seller for a fresh Circle Officer (CO) Land Possession Certificate (LPC) confirming undisputed physical possession.",
                    "Apply for Online Dakhil-Kharij (Mutation) on Bihar Bhumi immediately after Sale Deed (Kewala) execution.",
                    "Commission a licensed Amin to measure boundaries against the Mauza revenue map (Naksha) before erecting your boundary wall.",
                ],
                "red_flags": [
                    "Seller pushes for an unregistered agreement or GPA instead of a proper registered Kewala.",
                    "Physical boundaries don't match the Mauza Naksha or lack legal public road access.",
                    "Unresolved co-sharer (Pattidar) claims on joint family ancestral Khesra numbers.",
                ],
            },
            {
                "slug": "avoid-gair-mazarua-bhoodan-ceiling-land-bihar",
                "title": "Avoiding Gair Mazarua Aam/Khas, Bhoodan & Ceiling Disputes in Bihar",
                "category": "Risk Prevention",
                "state_scope": "Bihar",
                "read_minutes": 5,
                "summary": "The #1 legal trap for land buyers in Gaya and Bihar is unknowingly buying restricted government or Bhoodan land disguised as cheap residential plots.",
                "key_points": [
                    "Confirm the Khatiyan clearly reads 'Raiyati' (private freehold) and NOT Gair Mazarua Aam, Gair Mazarua Khas, or Kaiser-e-Hind.",
                    "Check Bihar Registration Department's prohibited/restricted Khesra list (Rok Suchi) before registry.",
                    "Verify the parcel is not Bhoodan, Bihar Land Ceiling surplus, Waqf, or acquired for NH-19/NH-22/IMC Gaya.",
                    "For plotted townships near Bodh Gaya or Bihta, verify project registration on rera.bihar.gov.in.",
                ],
                "red_flags": [
                    "Any Khatiyan remark showing Gair Mazarua Aam/Khas, Bakasht, Bhoodan, or Government/Riverbed land.",
                    "Suspiciously cheap plots in unapproved agricultural carvings without clear road gift deed.",
                    "Land inside ASI heritage buffer near Bodh Gaya monuments or railway/highway acquisition zones.",
                ],
            },
            {
                "slug": "bihar-land-units-katha-decimal-mvr-stamp-duty",
                "title": "Bihar Land Units (Decimal, Katha, Dhur, Bigha) & Stamp Duty (MVR) Guide",
                "category": "Costs & Units",
                "state_scope": "Gaya & Bihar",
                "read_minutes": 4,
                "summary": "In Gaya and Magadh, plot sizes are quoted in Katha, Dhur, and Decimal while registry fees depend on Bihar MVR circle rates. Here is the exact math.",
                "key_points": [
                    "1 Decimal (Dismil) = 435.6 sq.ft across all of Bihar (100 Decimal = 1 Acre).",
                    "In Gaya & Patna (Magadh standard), 1 Katha = 3.125 Decimal = 1,361.25 sq.ft; 1 Dhur = 68.06 sq.ft; 20 Katha = 1 Bigha.",
                    "Bihar Stamp Duty & Registration totals ~8.3% in urban Municipal/Nagar Parishad zones (6.3% stamp + 2% registration) and ~8.0% in rural Panchayat areas.",
                    "Check official Bihar MVR (Minimum Value Register) on nibandhan.bihar.gov.in before signing your Kewala.",
                ],
                "red_flags": [
                    "Confusing local Katha sizes across different Bihar districts — always write exact Decimal and Sq.Ft in the Sale Deed.",
                    "Undervaluing consideration below Bihar MVR circle rate triggers heavy stamp-duty penalties.",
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

        sample_consultations = [
            (
                "Anurag Kumar",
                "+91 94310 55412",
                "anurag.gaya@example.com",
                "Bodh Gaya",
                "₹40L - ₹55L",
                "Residential Plot",
                "Interested in the Domuhan–Bodh Gaya 2.5 Katha corner plot. Need Jamabandi Register-II copy and SBI plot loan check.",
                advisor_ids["priya-verma-bodhgaya"],
                1,
                "Scheduled",
                now_iso,
            ),
            (
                "Dr. Sunita Sharma",
                "+91 98352 11904",
                "sunita.sharma@example.com",
                "Gaya",
                "₹25L - ₹45L",
                "Residential Plot",
                "Looking for a clear-title plot near Gaya Airport / Cherki Road or Chandauti with easy Dakhil-Kharij.",
                advisor_ids["rajeshwar-sinha-gaya"],
                2,
                "New",
                now_iso,
            ),
        ]
        for row in sample_consultations:
            conn.execute(
                """
                INSERT INTO consultations (
                    buyer_name, buyer_phone, buyer_email, preferred_city,
                    budget_range, land_type, message, agent_id, plot_id,
                    status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
