from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import DATABASE_PATH
from app.services.calculator import calculate_plot_emi, format_inr

DEFAULT_CITY_COORDS: dict[str, tuple[float, float]] = {
    "Gaya": (24.7914, 85.0002),
    "Bodh Gaya": (24.6961, 84.9911),
    "Dobhi": (24.5364, 84.9102),
    "Patna": (25.5941, 85.1376),
    "Rajgir": (25.0279, 85.4192),
}

SEEDED_PLOT_COORDS: dict[str, tuple[float, float]] = {
    "bodh-gaya-domuhan-residential-plots": (24.7165, 84.9912),
    "gaya-airport-cherki-road-plots": (24.7485, 84.9532),
    "chandauti-tekari-road-corner-plot": (24.8054, 84.9718),
    "manpur-buniyadganj-gated-plots": (24.8098, 85.0286),
    "dobhi-nh19-commercial-logistics-land": (24.5364, 84.9102),
    "bodh-gaya-sujata-farmhouse-orchard": (24.7024, 85.0128),
    "patna-bihta-airport-corridor-plots": (25.5632, 84.8814),
    "rajgir-nalanda-eco-villa-land": (25.0279, 85.4192),
}

SEEDED_PLOT_ENRICHMENT: dict[str, dict[str, Any]] = {
    "bodh-gaya-domuhan-residential-plots": {
        "facing": "East",
        "is_corner": 1,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready for Construction",
        "seller_type": "RERA Developer",
        "bank_approved": 1,
        "locality_avg_sqft": 1480,
        "landmarks": [
            {"name": "Mahabodhi Temple (Bodh Gaya)", "distance": "3.4 km", "time": "8 mins", "type": "Landmark"},
            {"name": "Magadh University Main Gate", "distance": "2.1 km", "time": "5 mins", "type": "Education"},
            {"name": "Gaya International Airport", "distance": "5.8 km", "time": "12 mins", "type": "Airport"},
            {"name": "NH-22 (Gaya–Dobhi Four-Lane)", "distance": "1.2 km", "time": "3 mins", "type": "Highway"},
        ],
        "locality_ratings": {
            "overall": 4.7,
            "reviews_count": 118,
            "connectivity": 4.8,
            "water_power": 4.5,
            "safety": 4.8,
            "growth": 4.9,
            "pros": [
                "Flagship Bodh Gaya–Domuhan corridor with steady tourist & residential demand",
                "Clear Raiyati Jamabandi, Bihar RERA sanction & wide 30 ft PCC road",
                "12 mins to Gaya International Airport & NH-22 four-lane connectivity",
            ],
            "cons": [
                "Corner plots near Domuhan More appreciate quickly and sell fast",
                "Check seasonal drainage slope on interior plots off the main road",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 980},
            {"year": "2023", "rate": 1100},
            {"year": "2024", "rate": 1240},
            {"year": "2025", "rate": 1360},
            {"year": "2026", "rate": 1480},
        ],
    },
    "gaya-airport-cherki-road-plots": {
        "facing": "East",
        "is_corner": 0,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready for Construction",
        "seller_type": "RERA Developer",
        "bank_approved": 1,
        "locality_avg_sqft": 1320,
        "landmarks": [
            {"name": "Gaya International Airport", "distance": "3.2 km", "time": "7 mins", "type": "Airport"},
            {"name": "IIM Bodh Gaya Campus", "distance": "5.4 km", "time": "11 mins", "type": "Education"},
            {"name": "ANMMCH Medical College", "distance": "6.5 km", "time": "15 mins", "type": "Hospital"},
            {"name": "Gaya Railway Junction", "distance": "9.2 km", "time": "20 mins", "type": "Transit"},
        ],
        "locality_ratings": {
            "overall": 4.6,
            "reviews_count": 94,
            "connectivity": 4.7,
            "water_power": 4.5,
            "safety": 4.7,
            "growth": 4.8,
            "pros": [
                "Prime airport-belt residential zone close to IIM Bodh Gaya & OTA",
                "Clean online Jamabandi Register-II with updated 2025–26 Lagan receipt",
                "Bank loan approved by SBI & PNB for residential plot + construction",
            ],
            "cons": [
                "Verify AAI height clearance if planning multi-storey commercial buildings",
                "Public city bus frequency tapers after 9 PM",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 860},
            {"year": "2023", "rate": 970},
            {"year": "2024", "rate": 1090},
            {"year": "2025", "rate": 1210},
            {"year": "2026", "rate": 1320},
        ],
    },
    "chandauti-tekari-road-corner-plot": {
        "facing": "North-East",
        "is_corner": 1,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready to Register",
        "seller_type": "Direct Owner",
        "bank_approved": 1,
        "locality_avg_sqft": 1620,
        "landmarks": [
            {"name": "Gaya Junction Railway Station", "distance": "4.8 km", "time": "12 mins", "type": "Transit"},
            {"name": "ANMMCH Hospital & College", "distance": "3.6 km", "time": "10 mins", "type": "Hospital"},
            {"name": "Central University of South Bihar (CUSB)", "distance": "7.8 km", "time": "16 mins", "type": "Education"},
            {"name": "Gaya Collectorate & Civil Court", "distance": "5.2 km", "time": "14 mins", "type": "Landmark"},
        ],
        "locality_ratings": {
            "overall": 4.6,
            "reviews_count": 106,
            "connectivity": 4.7,
            "water_power": 4.6,
            "safety": 4.6,
            "growth": 4.7,
            "pros": [
                "Established family neighborhood near CUSB, schools & Gaya Junction",
                "North-East corner plot with 25 ft + 20 ft dual paved road frontage",
                "Complete 30-year Kewala chain, LPC & Nil Encumbrance verified",
            ],
            "cons": [
                "Peak morning traffic near Chandauti More towards station road",
                "Limited availability of large 2+ Katha single-owner plots",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 1120},
            {"year": "2023", "rate": 1240},
            {"year": "2024", "rate": 1370},
            {"year": "2025", "rate": 1500},
            {"year": "2026", "rate": 1620},
        ],
    },
    "manpur-buniyadganj-gated-plots": {
        "facing": "East",
        "is_corner": 0,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready for Construction",
        "seller_type": "RERA Developer",
        "bank_approved": 1,
        "locality_avg_sqft": 1180,
        "landmarks": [
            {"name": "Falgu River Bridge (Manpur)", "distance": "2.6 km", "time": "7 mins", "type": "Transit"},
            {"name": "Gaya–Nawada Four-Lane Highway", "distance": "1.5 km", "time": "4 mins", "type": "Highway"},
            {"name": "Gaya Junction (East Entry)", "distance": "5.5 km", "time": "14 mins", "type": "Transit"},
            {"name": "Manpur Textile & Patwa Toli Hub", "distance": "2.2 km", "time": "6 mins", "type": "Work Hub"},
        ],
        "locality_ratings": {
            "overall": 4.4,
            "reviews_count": 82,
            "connectivity": 4.5,
            "water_power": 4.4,
            "safety": 4.5,
            "growth": 4.6,
            "pros": [
                "Affordable entry ticket for first-time Gaya homebuilders",
                "Rapid residential expansion along Gaya–Nawada Bypass corridor",
                "Gated boundary with drainage, electric poles & clear Dakhil-Kharij",
            ],
            "cons": [
                "Falgu bridge approaches get busy during festival & Pitru Paksha season",
                "Best suited for end-use independent homes & mid-term appreciation",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 790},
            {"year": "2023", "rate": 880},
            {"year": "2024", "rate": 980},
            {"year": "2025", "rate": 1080},
            {"year": "2026", "rate": 1180},
        ],
    },
    "dobhi-nh19-commercial-logistics-land": {
        "facing": "North",
        "is_corner": 1,
        "is_gated": 0,
        "boundary_wall": 1,
        "possession_status": "Ready for Construction",
        "seller_type": "Direct Owner",
        "bank_approved": 1,
        "locality_avg_sqft": 1060,
        "landmarks": [
            {"name": "NH-19 (Grand Trunk Road) Junction", "distance": "0.6 km", "time": "2 mins", "type": "Highway"},
            {"name": "IMC Gaya (Amritsar–Kolkata Industrial Corridor)", "distance": "3.8 km", "time": "8 mins", "type": "Work Hub"},
            {"name": "Amas–Darbhanga Expressway Node", "distance": "4.5 km", "time": "9 mins", "type": "Highway"},
            {"name": "Bodh Gaya Town", "distance": "21 km", "time": "26 mins", "type": "Landmark"},
        ],
        "locality_ratings": {
            "overall": 4.6,
            "reviews_count": 76,
            "connectivity": 4.9,
            "water_power": 4.3,
            "safety": 4.5,
            "growth": 5.0,
            "pros": [
                "Directly positioned next to the Integrated Manufacturing Cluster (IMC) Gaya",
                "60 ft highway-link frontage ideal for warehouse, showroom, or motel",
                "100% Raiyati commercial-convertible land — outside NHAI acquisition strip",
            ],
            "cons": [
                "Heavy freight traffic on NH-19 corridor",
                "Social retail & schools are focused towards Dobhi bazaar & Bodh Gaya",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 610},
            {"year": "2023", "rate": 720},
            {"year": "2024", "rate": 830},
            {"year": "2025", "rate": 950},
            {"year": "2026", "rate": 1060},
        ],
    },
    "bodh-gaya-sujata-farmhouse-orchard": {
        "facing": "East",
        "is_corner": 0,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready to Register",
        "seller_type": "Direct Owner",
        "bank_approved": 0,
        "locality_avg_sqft": 410,
        "landmarks": [
            {"name": "Sujata Stupa (Bakrour)", "distance": "1.9 km", "time": "5 mins", "type": "Landmark"},
            {"name": "Mahabodhi Temple Complex", "distance": "3.8 km", "time": "10 mins", "type": "Landmark"},
            {"name": "Gaya International Airport", "distance": "8.4 km", "time": "16 mins", "type": "Airport"},
            {"name": "Bodh Gaya Eco-Tourism Belt", "distance": "2.4 km", "time": "6 mins", "type": "Landmark"},
        ],
        "locality_ratings": {
            "overall": 4.5,
            "reviews_count": 64,
            "connectivity": 4.3,
            "water_power": 4.6,
            "safety": 4.7,
            "growth": 4.7,
            "pros": [
                "Serene green parcel with mango/guava orchard & submersible borewell",
                "Ideal for boutique meditation retreat, weekend farmhouse, or organic farm",
                "Verified non-Gair Mazarua, non-Bhoodan Raiyati Khatiyan & fresh LPC",
            ],
            "cons": [
                "Agricultural/farmhouse zoning requires self-funding (limited bank plot loans)",
                "Verify ASI heritage buffer distance before permanent commercial construction",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 260},
            {"year": "2023", "rate": 295},
            {"year": "2024", "rate": 335},
            {"year": "2025", "rate": 375},
            {"year": "2026", "rate": 410},
        ],
    },
    "patna-bihta-airport-corridor-plots": {
        "facing": "East",
        "is_corner": 1,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready for Construction",
        "seller_type": "RERA Developer",
        "bank_approved": 1,
        "locality_avg_sqft": 2480,
        "landmarks": [
            {"name": "IIT Patna Campus (Bihta)", "distance": "4.2 km", "time": "9 mins", "type": "Education"},
            {"name": "Bihta Civil Airport Terminal", "distance": "5.1 km", "time": "11 mins", "type": "Airport"},
            {"name": "Danapur–Bihta Elevated Corridor", "distance": "2.3 km", "time": "5 mins", "type": "Highway"},
            {"name": "ESIC Medical College & Hospital", "distance": "4.8 km", "time": "10 mins", "type": "Hospital"},
        ],
        "locality_ratings": {
            "overall": 4.7,
            "reviews_count": 154,
            "connectivity": 4.8,
            "water_power": 4.5,
            "safety": 4.7,
            "growth": 4.9,
            "pros": [
                "Greater Patna's highest-appreciation corridor anchored by IIT & Bihta Airport",
                "Bihar RERA registered gated township with concrete roads & drainage",
                "Instant bank loan approval from major nationalized & private banks",
            ],
            "cons": [
                "Danapur–Patna main approach sees peak traffic until elevated corridor fully opens",
                "Premium rates compared to outer Gaya residential belts",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 1650},
            {"year": "2023", "rate": 1860},
            {"year": "2024", "rate": 2080},
            {"year": "2025", "rate": 2290},
            {"year": "2026", "rate": 2480},
        ],
    },
    "rajgir-nalanda-eco-villa-land": {
        "facing": "North-East",
        "is_corner": 0,
        "is_gated": 1,
        "boundary_wall": 1,
        "possession_status": "Ready to Register",
        "seller_type": "RERA Developer",
        "bank_approved": 1,
        "locality_avg_sqft": 1240,
        "landmarks": [
            {"name": "Nalanda International University", "distance": "3.6 km", "time": "8 mins", "type": "Education"},
            {"name": "Rajgir Glass Bridge & Nature Safari", "distance": "6.2 km", "time": "14 mins", "type": "Landmark"},
            {"name": "Rajgir International Sports Complex", "distance": "4.9 km", "time": "11 mins", "type": "Landmark"},
            {"name": "Rajgir Railway Station", "distance": "4.1 km", "time": "10 mins", "type": "Transit"},
        ],
        "locality_ratings": {
            "overall": 4.6,
            "reviews_count": 79,
            "connectivity": 4.5,
            "water_power": 4.6,
            "safety": 4.8,
            "growth": 4.8,
            "pros": [
                "Fast-growing Bihar tourism, education & sports hub near Gaya–Rajgir belt",
                "Clean Raiyati plot with scenic hills view & paved 25 ft access road",
                "High homestay, resort & retirement villa potential",
            ],
            "cons": [
                "Forest & hill-foot eco-zone parcels require careful boundary survey (Amin map)",
                "Peak tourist weekends see heavier traffic near main bazaar",
            ],
        },
        "price_trend": [
            {"year": "2022", "rate": 810},
            {"year": "2023", "rate": 910},
            {"year": "2024", "rate": 1020},
            {"year": "2025", "rate": 1130},
            {"year": "2026", "rate": 1240},
        ],
    },
}


class Database:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DATABASE_PATH

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    state TEXT NOT NULL,
                    city TEXT NOT NULL,
                    specialties_json TEXT NOT NULL,
                    languages_json TEXT NOT NULL,
                    experience_years INTEGER NOT NULL,
                    verified_deals INTEGER NOT NULL,
                    rating REAL NOT NULL,
                    rera_reg TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT NOT NULL,
                    bio TEXT NOT NULL,
                    consultation_fee_inr INTEGER NOT NULL DEFAULT 0,
                    avatar_initials TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS land_plots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    state TEXT NOT NULL,
                    city TEXT NOT NULL,
                    locality TEXT NOT NULL,
                    land_type TEXT NOT NULL,
                    area_sqft REAL NOT NULL,
                    area_display TEXT NOT NULL,
                    price_inr INTEGER NOT NULL,
                    price_per_sqft INTEGER NOT NULL,
                    rera_id TEXT NOT NULL,
                    title_status TEXT NOT NULL,
                    legal_docs_json TEXT NOT NULL,
                    zoning TEXT NOT NULL,
                    road_width_ft INTEGER NOT NULL,
                    water_source TEXT NOT NULL,
                    electricity TEXT NOT NULL,
                    highlights_json TEXT NOT NULL,
                    description TEXT NOT NULL,
                    verified_score INTEGER NOT NULL DEFAULT 92,
                    agent_id INTEGER NOT NULL,
                    is_featured INTEGER NOT NULL DEFAULT 0,
                    accent_theme TEXT NOT NULL DEFAULT 'emerald',
                    latitude REAL NOT NULL DEFAULT 24.7914,
                    longitude REAL NOT NULL DEFAULT 85.0002,
                    facing TEXT NOT NULL DEFAULT 'East',
                    is_corner INTEGER NOT NULL DEFAULT 0,
                    is_gated INTEGER NOT NULL DEFAULT 1,
                    boundary_wall INTEGER NOT NULL DEFAULT 1,
                    possession_status TEXT NOT NULL DEFAULT 'Ready for Construction',
                    seller_type TEXT NOT NULL DEFAULT 'RERA Developer',
                    bank_approved INTEGER NOT NULL DEFAULT 1,
                    locality_avg_sqft INTEGER NOT NULL DEFAULT 0,
                    landmarks_json TEXT NOT NULL DEFAULT '[]',
                    locality_ratings_json TEXT NOT NULL DEFAULT '{}',
                    price_trend_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (agent_id) REFERENCES agents(id)
                );

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('buyer', 'agent')),
                    agent_id INTEGER,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (agent_id) REFERENCES agents(id)
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS saved_plots (
                    user_id INTEGER NOT NULL,
                    plot_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, plot_id),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (plot_id) REFERENCES land_plots(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS consultations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    buyer_name TEXT NOT NULL,
                    buyer_phone TEXT NOT NULL,
                    buyer_email TEXT NOT NULL DEFAULT '',
                    preferred_city TEXT NOT NULL DEFAULT '',
                    budget_range TEXT NOT NULL DEFAULT '',
                    land_type TEXT NOT NULL DEFAULT '',
                    message TEXT NOT NULL DEFAULT '',
                    agent_id INTEGER,
                    plot_id INTEGER,
                    user_id INTEGER,
                    status TEXT NOT NULL DEFAULT 'New',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (agent_id) REFERENCES agents(id),
                    FOREIGN KEY (plot_id) REFERENCES land_plots(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS buyer_guides (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    slug TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    state_scope TEXT NOT NULL,
                    read_minutes INTEGER NOT NULL,
                    summary TEXT NOT NULL,
                    key_points_json TEXT NOT NULL,
                    red_flags_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS document_analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    filename TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    safety_score INTEGER NOT NULL,
                    risk_level TEXT NOT NULL,
                    page_count INTEGER NOT NULL DEFAULT 1,
                    report_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS saved_searches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    label TEXT NOT NULL,
                    query_string TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT '',
                    land_type TEXT NOT NULL DEFAULT '',
                    max_budget_lakhs TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS land_submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_name TEXT NOT NULL,
                    owner_phone TEXT NOT NULL,
                    owner_email TEXT NOT NULL DEFAULT '',
                    seller_role TEXT NOT NULL DEFAULT 'Landowner',
                    title TEXT NOT NULL,
                    state TEXT NOT NULL,
                    city TEXT NOT NULL,
                    locality TEXT NOT NULL,
                    land_type TEXT NOT NULL,
                    area_sqft REAL NOT NULL,
                    area_display TEXT NOT NULL,
                    expected_price_inr INTEGER NOT NULL,
                    facing TEXT NOT NULL DEFAULT 'East',
                    is_corner INTEGER NOT NULL DEFAULT 0,
                    is_gated INTEGER NOT NULL DEFAULT 0,
                    rera_or_survey_no TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Pending Verification',
                    created_at TEXT NOT NULL
                );
                """
            )
            self._apply_migrations(conn)

    @staticmethod
    def _apply_migrations(conn: sqlite3.Connection) -> None:
        """Safely upgrade existing local SQLite databases without losing data."""
        plot_cols = {row["name"] for row in conn.execute("PRAGMA table_info(land_plots)").fetchall()}
        migrations = [
            ("latitude", "REAL NOT NULL DEFAULT 24.7914"),
            ("longitude", "REAL NOT NULL DEFAULT 85.0002"),
            ("facing", "TEXT NOT NULL DEFAULT 'East'"),
            ("is_corner", "INTEGER NOT NULL DEFAULT 0"),
            ("is_gated", "INTEGER NOT NULL DEFAULT 1"),
            ("boundary_wall", "INTEGER NOT NULL DEFAULT 1"),
            ("possession_status", "TEXT NOT NULL DEFAULT 'Ready for Construction'"),
            ("seller_type", "TEXT NOT NULL DEFAULT 'RERA Developer'"),
            ("bank_approved", "INTEGER NOT NULL DEFAULT 1"),
            ("locality_avg_sqft", "INTEGER NOT NULL DEFAULT 0"),
            ("landmarks_json", "TEXT NOT NULL DEFAULT '[]'"),
            ("locality_ratings_json", "TEXT NOT NULL DEFAULT '{}'"),
            ("price_trend_json", "TEXT NOT NULL DEFAULT '[]'"),
        ]
        for col_name, col_def in migrations:
            if col_name not in plot_cols:
                conn.execute(f"ALTER TABLE land_plots ADD COLUMN {col_name} {col_def}")

        # Backfill accurate seeded plot coordinates if defaults are present
        for slug, (lat, lng) in SEEDED_PLOT_COORDS.items():
            conn.execute(
                "UPDATE land_plots SET latitude = ?, longitude = ? WHERE slug = ? AND (latitude = 20.5937 OR latitude IS NULL)",
                (lat, lng, slug),
            )

        # Backfill 99acres plot attributes, landmarks, ratings & price trends for seeded plots
        for slug, meta in SEEDED_PLOT_ENRICHMENT.items():
            conn.execute(
                """
                UPDATE land_plots
                SET facing = ?, is_corner = ?, is_gated = ?, boundary_wall = ?,
                    possession_status = ?, seller_type = ?, bank_approved = ?,
                    locality_avg_sqft = ?, landmarks_json = ?, locality_ratings_json = ?,
                    price_trend_json = ?
                WHERE slug = ? AND (locality_avg_sqft = 0 OR landmarks_json = '[]')
                """,
                (
                    meta["facing"],
                    meta["is_corner"],
                    meta["is_gated"],
                    meta["boundary_wall"],
                    meta["possession_status"],
                    meta["seller_type"],
                    meta["bank_approved"],
                    meta["locality_avg_sqft"],
                    json.dumps(meta["landmarks"]),
                    json.dumps(meta["locality_ratings"]),
                    json.dumps(meta["price_trend"]),
                    slug,
                ),
            )

        cons_cols = {row["name"] for row in conn.execute("PRAGMA table_info(consultations)").fetchall()}
        if "user_id" not in cons_cols:
            conn.execute("ALTER TABLE consultations ADD COLUMN user_id INTEGER")

    @staticmethod
    def _deserialize_agent(row: sqlite3.Row | None) -> Optional[dict[str, Any]]:
        if row is None:
            return None
        d = dict(row)
        d["specialties"] = json.loads(d.pop("specialties_json"))
        d["languages"] = json.loads(d.pop("languages_json"))
        d["verified"] = bool(d["verified"])
        return d

    @staticmethod
    def _deserialize_plot(row: sqlite3.Row | None) -> Optional[dict[str, Any]]:
        if row is None:
            return None
        d = dict(row)
        d["legal_docs_verified"] = json.loads(d.pop("legal_docs_json"))
        d["highlights"] = json.loads(d.pop("highlights_json"))
        d["is_featured"] = bool(d["is_featured"])
        d["is_corner"] = bool(d.get("is_corner", 0))
        d["is_gated"] = bool(d.get("is_gated", 0))
        d["boundary_wall"] = bool(d.get("boundary_wall", 0))
        d["bank_approved"] = bool(d.get("bank_approved", 0))
        d["landmarks"] = json.loads(d.pop("landmarks_json", "[]") or "[]")
        d["locality_ratings"] = json.loads(d.pop("locality_ratings_json", "{}") or "{}")
        d["price_trend"] = json.loads(d.pop("price_trend_json", "[]") or "[]")

        # Derived UI analytics (Expedia score + 99acres fair-value & EMI preview)
        score = int(d.get("verified_score", 90))
        d["trust_score_10"] = round(score / 10.0, 1)
        d["trust_label"] = "Exceptional" if score >= 95 else ("Title Verified+" if score >= 92 else "Verified")

        avg_sqft = int(d.get("locality_avg_sqft") or 0)
        rate = int(d.get("price_per_sqft") or 0)
        if avg_sqft > 0 and rate > 0:
            diff_pct = round(((rate - avg_sqft) / avg_sqft) * 100.0, 1)
            d["price_vs_avg_pct"] = diff_pct
            if diff_pct <= -2.0:
                d["value_badge"] = f"{abs(diff_pct):.0f}% Below Locality Avg"
            elif diff_pct <= 3.0:
                d["value_badge"] = "Fair Market Value"
            else:
                d["value_badge"] = "Prime Corridor Rate"
        else:
            d["price_vs_avg_pct"] = 0.0
            d["value_badge"] = "Market Verified"

        if d["price_trend"] and len(d["price_trend"]) >= 2:
            first_rate = float(d["price_trend"][0]["rate"])
            last_rate = float(d["price_trend"][-1]["rate"])
            d["trend_growth_pct"] = round(((last_rate - first_rate) / max(1.0, first_rate)) * 100.0, 1)
        else:
            d["trend_growth_pct"] = 0.0

        emi_info = calculate_plot_emi(float(d["price_inr"]))
        d["est_emi_monthly_inr"] = emi_info["monthly_emi_inr"]
        d["est_emi_short"] = (
            f"₹{emi_info['monthly_emi_inr'] / 1000:.0f}K/mo"
            if emi_info["monthly_emi_inr"] >= 1000
            else f"₹{emi_info['monthly_emi_inr']}/mo"
        )
        d["price_formatted"] = format_inr(d["price_inr"])
        return d

    @staticmethod
    def _deserialize_guide(row: sqlite3.Row | None) -> Optional[dict[str, Any]]:
        if row is None:
            return None
        d = dict(row)
        d["key_points"] = json.loads(d.pop("key_points_json"))
        d["red_flags"] = json.loads(d.pop("red_flags_json"))
        return d

    def count_agents(self) -> int:
        with self.connection() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM agents").fetchone()
            return int(row["cnt"])

    # ---- Users & Auth Sessions ----

    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT u.*, a.name AS agent_profile_name, a.city AS agent_profile_city
                FROM users u
                LEFT JOIN agents a ON a.id = u.agent_id
                WHERE LOWER(u.email) = LOWER(?)
                """,
                (email.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT u.*, a.name AS agent_profile_name, a.city AS agent_profile_city
                FROM users u
                LEFT JOIN agents a ON a.id = u.agent_id
                WHERE u.id = ?
                """,
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_user(
        self,
        name: str,
        email: str,
        phone: str,
        password_hash: str,
        role: str = "buyer",
        agent_id: Optional[int] = None,
        city: str = "Gaya",
        state: str = "Bihar",
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            resolved_agent_id = agent_id
            if role == "agent" and resolved_agent_id is None:
                # Create an associated advisor directory profile for newly registered advisors
                slug_base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "advisor"
                suffix = datetime.now(timezone.utc).strftime("%H%M%S%f")[:8]
                initials = "".join(part[0].upper() for part in name.split()[:2]) or "AD"
                cur_a = conn.execute(
                    """
                    INSERT INTO agents (
                        slug, name, title, state, city, specialties_json,
                        languages_json, experience_years, verified_deals, rating,
                        rera_reg, phone, email, bio, consultation_fee_inr,
                        avatar_initials, verified
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1)
                    """,
                    (
                        f"{slug_base}-{suffix}",
                        name.strip(),
                        "Bihar Land Advisory Partner",
                        state.strip() or "Bihar",
                        city.strip() or "Gaya",
                        json.dumps(["Residential Plots", "Jamabandi & Khatiyan Audit", "Dakhil-Kharij Support"]),
                        json.dumps(["Hindi", "Magahi", "English"]),
                        5,
                        18,
                        4.7,
                        "Bihar RERA Partner Onboarding",
                        phone.strip() or "+91 94310 00000",
                        email.strip().lower(),
                        f"BhoomiMitra partner advisor helping land buyers across {city}, {state} with Jamabandi checks, LPC verification, and site visits.",
                        initials,
                    ),
                )
                resolved_agent_id = int(cur_a.lastrowid)

            cur = conn.execute(
                """
                INSERT INTO users (name, email, phone, password_hash, role, agent_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name.strip(), email.strip().lower(), phone.strip(), password_hash, role, resolved_agent_id, now_iso),
            )
            uid = int(cur.lastrowid)
        user = self.get_user_by_id(uid)
        assert user is not None
        return user

    def create_session(self, user_id: int, token: str, ttl_days: int = 14) -> None:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=ttl_days)
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token, user_id, expires.isoformat(timespec="seconds"), now.isoformat(timespec="seconds")),
            )

    def get_user_by_session(self, token: str) -> Optional[dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT u.*, a.name AS agent_profile_name, a.city AS agent_profile_city
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                LEFT JOIN agents a ON a.id = u.agent_id
                WHERE s.token = ? AND s.expires_at > ?
                """,
                (token, now_iso),
            ).fetchone()
            return dict(row) if row else None

    def delete_session(self, token: str) -> None:
        with self.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))

    # ---- Saved Plots (Buyer Shortlist) ----

    def toggle_saved_plot(self, user_id: int, plot_id: int) -> bool:
        """Toggle bookmark for a plot. Returns True if now saved, False if removed."""
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM saved_plots WHERE user_id = ? AND plot_id = ?",
                (user_id, plot_id),
            ).fetchone()
            if exists:
                conn.execute("DELETE FROM saved_plots WHERE user_id = ? AND plot_id = ?", (user_id, plot_id))
                return False
            conn.execute(
                "INSERT INTO saved_plots (user_id, plot_id, created_at) VALUES (?, ?, ?)",
                (user_id, plot_id, now_iso),
            )
            return True

    def list_saved_plot_ids(self, user_id: int) -> set[int]:
        with self.connection() as conn:
            rows = conn.execute("SELECT plot_id FROM saved_plots WHERE user_id = ?", (user_id,)).fetchall()
            return {int(r["plot_id"]) for r in rows}

    def list_saved_plots(self, user_id: int) -> list[dict[str, Any]]:
        sql = """
            SELECT p.*, a.name AS agent_name, a.city AS agent_city, a.rera_reg AS agent_rera
            FROM saved_plots sp
            JOIN land_plots p ON p.id = sp.plot_id
            JOIN agents a ON a.id = p.agent_id
            WHERE sp.user_id = ?
            ORDER BY sp.created_at DESC
        """
        with self.connection() as conn:
            rows = conn.execute(sql, (user_id,)).fetchall()
            return [self._deserialize_plot(r) for r in rows if r is not None]  # type: ignore[misc]

    # ---- Agents & Plots ----

    def list_agents(
        self,
        state: Optional[str] = None,
        city: Optional[str] = None,
        specialty: Optional[str] = None,
        q: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM agents WHERE 1=1"
        params: list[Any] = []
        if state:
            sql += " AND LOWER(state) = LOWER(?)"
            params.append(state.strip())
        if city:
            sql += " AND LOWER(city) LIKE ?"
            params.append(f"%{city.strip().lower()}%")
        if specialty:
            sql += " AND LOWER(specialties_json) LIKE ?"
            params.append(f"%{specialty.strip().lower()}%")
        if q:
            like = f"%{q.strip().lower()}%"
            sql += " AND (LOWER(name) LIKE ? OR LOWER(city) LIKE ? OR LOWER(state) LIKE ? OR LOWER(bio) LIKE ?)"
            params.extend([like, like, like, like])
        sql += " ORDER BY rating DESC, verified_deals DESC"
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._deserialize_agent(r) for r in rows if r is not None]  # type: ignore[misc]

    def get_agent(self, agent_id: int) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
            return self._deserialize_agent(row)

    def get_agent_by_slug(self, slug: str) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM agents WHERE slug = ?", (slug,)).fetchone()
            return self._deserialize_agent(row)

    def list_plots(
        self,
        state: Optional[str] = None,
        city: Optional[str] = None,
        land_type: Optional[str] = None,
        max_price_inr: Optional[int] = None,
        min_price_inr: Optional[int] = None,
        min_area_sqft: Optional[float] = None,
        facing: Optional[str] = None,
        corner_only: bool = False,
        gated_only: bool = False,
        boundary_only: bool = False,
        bank_approved_only: bool = False,
        possession_status: Optional[str] = None,
        seller_type: Optional[str] = None,
        sort_by: str = "recommended",
        q: Optional[str] = None,
        featured_only: bool = False,
        agent_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT p.*, a.name AS agent_name, a.city AS agent_city, a.rera_reg AS agent_rera
            FROM land_plots p
            JOIN agents a ON a.id = p.agent_id
            WHERE 1=1
        """
        params: list[Any] = []
        if state:
            sql += " AND LOWER(p.state) = LOWER(?)"
            params.append(state.strip())
        if city:
            sql += " AND LOWER(p.city) LIKE ?"
            params.append(f"%{city.strip().lower()}%")
        if land_type:
            sql += " AND LOWER(p.land_type) = LOWER(?)"
            params.append(land_type.strip())
        if max_price_inr is not None and max_price_inr > 0:
            sql += " AND p.price_inr <= ?"
            params.append(max_price_inr)
        if min_price_inr is not None and min_price_inr > 0:
            sql += " AND p.price_inr >= ?"
            params.append(min_price_inr)
        if min_area_sqft is not None and min_area_sqft > 0:
            sql += " AND p.area_sqft >= ?"
            params.append(min_area_sqft)
        if facing:
            sql += " AND LOWER(p.facing) = LOWER(?)"
            params.append(facing.strip())
        if corner_only:
            sql += " AND p.is_corner = 1"
        if gated_only:
            sql += " AND p.is_gated = 1"
        if boundary_only:
            sql += " AND p.boundary_wall = 1"
        if bank_approved_only:
            sql += " AND p.bank_approved = 1"
        if possession_status:
            sql += " AND LOWER(p.possession_status) = LOWER(?)"
            params.append(possession_status.strip())
        if seller_type:
            sql += " AND LOWER(p.seller_type) = LOWER(?)"
            params.append(seller_type.strip())
        if featured_only:
            sql += " AND p.is_featured = 1"
        if agent_id is not None:
            sql += " AND p.agent_id = ?"
            params.append(agent_id)
        if q:
            like = f"%{q.strip().lower()}%"
            sql += (
                " AND (LOWER(p.title) LIKE ? OR LOWER(p.city) LIKE ? "
                "OR LOWER(p.locality) LIKE ? OR LOWER(p.state) LIKE ? "
                "OR LOWER(p.land_type) LIKE ? OR LOWER(p.description) LIKE ?)"
            )
            params.extend([like, like, like, like, like, like])

        order_map = {
            "price_asc": "p.price_inr ASC, p.verified_score DESC",
            "price_desc": "p.price_inr DESC, p.verified_score DESC",
            "rate_asc": "p.price_per_sqft ASC, p.verified_score DESC",
            "score_desc": "p.verified_score DESC, p.price_inr ASC",
            "area_desc": "p.area_sqft DESC, p.verified_score DESC",
        }
        order_clause = order_map.get(sort_by, "p.is_featured DESC, p.verified_score DESC, p.id DESC")
        sql += f" ORDER BY {order_clause}"
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._deserialize_plot(r) for r in rows if r is not None]  # type: ignore[misc]

    def get_plots_by_ids(self, plot_ids: list[int]) -> list[dict[str, Any]]:
        clean_ids = [int(pid) for pid in plot_ids if int(pid) > 0][:4]
        if not clean_ids:
            return []
        placeholders = ",".join("?" for _ in clean_ids)
        sql = f"""
            SELECT p.*, a.name AS agent_name, a.city AS agent_city, a.rera_reg AS agent_rera
            FROM land_plots p
            JOIN agents a ON a.id = p.agent_id
            WHERE p.id IN ({placeholders})
        """
        with self.connection() as conn:
            rows = conn.execute(sql, clean_ids).fetchall()
            by_id = {int(r["id"]): self._deserialize_plot(r) for r in rows}
            return [by_id[pid] for pid in clean_ids if pid in by_id and by_id[pid] is not None]  # type: ignore[misc]

    def get_plot(self, plot_id: int) -> Optional[dict[str, Any]]:
        sql = """
            SELECT p.*, a.name AS agent_name, a.city AS agent_city, a.rera_reg AS agent_rera
            FROM land_plots p
            JOIN agents a ON a.id = p.agent_id
            WHERE p.id = ?
        """
        with self.connection() as conn:
            row = conn.execute(sql, (plot_id,)).fetchone()
            return self._deserialize_plot(row)

    def create_plot(self, data: dict[str, Any]) -> dict[str, Any]:
        slug_base = re.sub(r"[^a-z0-9]+", "-", data["title"].lower()).strip("-")[:50]
        timestamp_suffix = datetime.now(timezone.utc).strftime("%H%M%S%f")[:10]
        slug = f"{slug_base}-{timestamp_suffix}"
        price_per_sqft = max(1, int(round(data["price_inr"] / max(1.0, float(data["area_sqft"])))))
        highlights = [h.strip() for h in str(data.get("highlights", "")).split(",") if h.strip()]
        if not highlights:
            highlights = ["Verified Boundary Survey", "Direct Road Access"]
        legal_docs = [
            "Bihar Bhumi Jamabandi & Khatiyan Verified",
            "30-Year Sub-Registrar Encumbrance Certificate (EC)",
            f"Approval: {data.get('rera_id', 'In Review')}",
            "Online Lagan & Physical Amin Survey Checked",
        ]
        default_lat, default_lng = DEFAULT_CITY_COORDS.get(str(data["city"]), (24.7914, 85.0002))
        lat = float(data["latitude"]) if data.get("latitude") is not None else default_lat
        lng = float(data["longitude"]) if data.get("longitude") is not None else default_lng
        default_trend = [
            {"year": "2022", "rate": max(100, int(round(price_per_sqft * 0.72)))},
            {"year": "2023", "rate": max(100, int(round(price_per_sqft * 0.80)))},
            {"year": "2024", "rate": max(100, int(round(price_per_sqft * 0.88)))},
            {"year": "2025", "rate": max(100, int(round(price_per_sqft * 0.95)))},
            {"year": "2026", "rate": max(100, int(round(price_per_sqft * 1.04)))},
        ]
        default_ratings = {
            "overall": 4.4,
            "reviews_count": 24,
            "connectivity": 4.4,
            "water_power": 4.3,
            "safety": 4.5,
            "growth": 4.6,
            "pros": ["Clear road frontage & growing residential belt", "RERA/title verification completed"],
            "cons": ["Independent physical demarcation recommended prior to registration"],
        }
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            cur = conn.execute(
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
                    slug,
                    data["title"],
                    data["state"],
                    data["city"],
                    data["locality"],
                    data["land_type"],
                    float(data["area_sqft"]),
                    data["area_display"],
                    int(data["price_inr"]),
                    price_per_sqft,
                    data.get("rera_id", "RERA Verification Pending"),
                    data.get("title_status", "Clear Title (30-Yr EC Checked)"),
                    json.dumps(legal_docs),
                    data.get("zoning", "Residential (R-Zone)"),
                    int(data.get("road_width_ft", 30)),
                    data.get("water_source", "Borewell & Municipal Line"),
                    data.get("electricity", "3-Phase Available"),
                    json.dumps(highlights),
                    data["description"],
                    89,
                    int(data["agent_id"]),
                    0,
                    "emerald",
                    lat,
                    lng,
                    data.get("facing", "East"),
                    1 if data.get("is_corner") else 0,
                    1 if data.get("is_gated", True) else 0,
                    1 if data.get("boundary_wall", True) else 0,
                    data.get("possession_status", "Ready for Construction"),
                    data.get("seller_type", "RERA Developer"),
                    1 if data.get("bank_approved", True) else 0,
                    int(round(price_per_sqft * 1.04)),
                    json.dumps([]),
                    json.dumps(default_ratings),
                    json.dumps(default_trend),
                    now_iso,
                ),
            )
            new_id = int(cur.lastrowid)
        created = self.get_plot(new_id)
        assert created is not None
        return created

    # ---- Consultations ----

    def create_consultation(self, data: dict[str, Any]) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO consultations (
                    buyer_name, buyer_phone, buyer_email, preferred_city,
                    budget_range, land_type, message, agent_id, plot_id,
                    user_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'New', ?)
                """,
                (
                    data["buyer_name"],
                    data["buyer_phone"],
                    data.get("buyer_email", ""),
                    data.get("preferred_city", ""),
                    data.get("budget_range", "₹25L - ₹75L"),
                    data.get("land_type", "Residential Plot"),
                    data.get("message", ""),
                    data.get("agent_id"),
                    data.get("plot_id"),
                    data.get("user_id"),
                    now_iso,
                ),
            )
            new_id = int(cur.lastrowid)
        created = self.get_consultation(new_id)
        assert created is not None
        return created

    def get_consultation(self, consultation_id: int) -> Optional[dict[str, Any]]:
        sql = """
            SELECT c.*, a.name AS agent_name, p.title AS plot_title
            FROM consultations c
            LEFT JOIN agents a ON a.id = c.agent_id
            LEFT JOIN land_plots p ON p.id = c.plot_id
            WHERE c.id = ?
        """
        with self.connection() as conn:
            row = conn.execute(sql, (consultation_id,)).fetchone()
            return dict(row) if row else None

    def list_consultations(
        self,
        agent_id: Optional[int] = None,
        user_id: Optional[int] = None,
        buyer_email: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT c.*, a.name AS agent_name, p.title AS plot_title
            FROM consultations c
            LEFT JOIN agents a ON a.id = c.agent_id
            LEFT JOIN land_plots p ON p.id = c.plot_id
            WHERE 1=1
        """
        params: list[Any] = []
        if agent_id is not None:
            sql += " AND c.agent_id = ?"
            params.append(agent_id)
        if user_id is not None and buyer_email:
            sql += " AND (c.user_id = ? OR LOWER(c.buyer_email) = LOWER(?))"
            params.extend([user_id, buyer_email])
        elif user_id is not None:
            sql += " AND c.user_id = ?"
            params.append(user_id)
        sql += " ORDER BY c.id DESC"
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def update_consultation_status(self, consultation_id: int, status: str) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            conn.execute(
                "UPDATE consultations SET status = ? WHERE id = ?",
                (status, consultation_id),
            )
        return self.get_consultation(consultation_id)

    # ---- Document Analyses ----

    def save_document_analysis(
        self,
        analysis: dict[str, Any],
        user_id: Optional[int] = None,
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO document_analyses (
                    user_id, filename, doc_type, safety_score, risk_level,
                    page_count, report_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    analysis["filename"],
                    analysis["doc_type"],
                    int(analysis["safety_score"]),
                    analysis["risk_level"],
                    int(analysis.get("page_count", 1)),
                    json.dumps(analysis),
                    now_iso,
                ),
            )
            aid = int(cur.lastrowid)
        saved = self.get_document_analysis(aid)
        assert saved is not None
        return saved

    def get_document_analysis(self, analysis_id: int) -> Optional[dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM document_analyses WHERE id = ?", (analysis_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["report"] = json.loads(d.pop("report_json"))
            return d

    def list_document_analyses(self, user_id: Optional[int] = None, limit: int = 8) -> list[dict[str, Any]]:
        sql = "SELECT * FROM document_analyses"
        params: list[Any] = []
        if user_id is not None:
            sql += " WHERE user_id = ?"
            params.append(user_id)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["report"] = json.loads(d.pop("report_json"))
                out.append(d)
            return out

    # ---- Saved Searches (Buyer Alerts) ----

    def create_saved_search(
        self,
        user_id: int,
        label: str,
        query_string: str,
        state: str = "",
        land_type: str = "",
        max_budget_lakhs: str = "",
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO saved_searches (
                    user_id, label, query_string, state, land_type, max_budget_lakhs, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, label.strip(), query_string.strip(), state.strip(), land_type.strip(), max_budget_lakhs.strip(), now_iso),
            )
            sid = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM saved_searches WHERE id = ?", (sid,)).fetchone()
            return dict(row)

    def list_saved_searches(self, user_id: int) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM saved_searches WHERE user_id = ? ORDER BY id DESC",
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_saved_search(self, search_id: int, user_id: int) -> bool:
        with self.connection() as conn:
            cur = conn.execute(
                "DELETE FROM saved_searches WHERE id = ? AND user_id = ?",
                (search_id, user_id),
            )
            return cur.rowcount > 0

    # ---- Landowner Submissions ("Post Your Land") ----

    def create_land_submission(self, data: dict[str, Any]) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO land_submissions (
                    owner_name, owner_phone, owner_email, seller_role, title,
                    state, city, locality, land_type, area_sqft, area_display,
                    expected_price_inr, facing, is_corner, is_gated,
                    rera_or_survey_no, notes, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending Verification', ?)
                """,
                (
                    data["owner_name"].strip(),
                    data["owner_phone"].strip(),
                    data.get("owner_email", "").strip(),
                    data.get("seller_role", "Landowner").strip(),
                    data["title"].strip(),
                    data["state"].strip(),
                    data["city"].strip(),
                    data["locality"].strip(),
                    data["land_type"].strip(),
                    float(data["area_sqft"]),
                    data["area_display"].strip(),
                    int(data["expected_price_inr"]),
                    data.get("facing", "East").strip(),
                    1 if data.get("is_corner") else 0,
                    1 if data.get("is_gated") else 0,
                    data.get("rera_or_survey_no", "").strip(),
                    data.get("notes", "").strip(),
                    now_iso,
                ),
            )
            sid = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM land_submissions WHERE id = ?", (sid,)).fetchone()
            return dict(row)

    def list_land_submissions(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM land_submissions ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    # ---- Guides & Stats ----

    def list_guides(self, category: Optional[str] = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM buyer_guides WHERE 1=1"
        params: list[Any] = []
        if category:
            sql += " AND LOWER(category) = LOWER(?)"
            params.append(category.strip())
        sql += " ORDER BY id ASC"
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._deserialize_guide(r) for r in rows if r is not None]  # type: ignore[misc]

    def list_distinct_states(self) -> list[str]:
        with self.connection() as conn:
            rows = conn.execute("SELECT DISTINCT state FROM land_plots ORDER BY state ASC").fetchall()
            return [str(r["state"]) for r in rows]

    def list_distinct_cities(self) -> list[str]:
        with self.connection() as conn:
            rows = conn.execute("SELECT DISTINCT city FROM land_plots ORDER BY city ASC").fetchall()
            return [str(r["city"]) for r in rows]

    def list_distinct_land_types(self) -> list[str]:
        with self.connection() as conn:
            rows = conn.execute("SELECT DISTINCT land_type FROM land_plots ORDER BY land_type ASC").fetchall()
            return [str(r["land_type"]) for r in rows]

    def get_dashboard_stats(self) -> dict[str, int]:
        with self.connection() as conn:
            plots = int(conn.execute("SELECT COUNT(*) FROM land_plots").fetchone()[0])
            agents = int(conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0])
            consultations = int(conn.execute("SELECT COUNT(*) FROM consultations").fetchone()[0])
            states = int(conn.execute("SELECT COUNT(DISTINCT state) FROM land_plots").fetchone()[0])
            cities = int(conn.execute("SELECT COUNT(DISTINCT city) FROM land_plots").fetchone()[0])
            docs = int(conn.execute("SELECT COUNT(*) FROM document_analyses").fetchone()[0])
            submissions = int(conn.execute("SELECT COUNT(*) FROM land_submissions").fetchone()[0])
        return {
            "total_plots": plots,
            "total_agents": agents,
            "total_consultations": consultations,
            "total_states": states,
            "total_cities": cities,
            "total_doc_scans": docs,
            "total_submissions": submissions,
        }


db = Database()
