from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import DATABASE_PATH

DEFAULT_STATE_COORDS: dict[str, tuple[float, float]] = {
    "Maharashtra": (18.5204, 73.8567),
    "Karnataka": (12.9716, 77.5946),
    "Telangana": (17.3850, 78.4867),
    "Tamil Nadu": (13.0827, 80.2707),
    "Gujarat": (23.0225, 72.5714),
    "Uttar Pradesh": (28.4744, 77.5040),
}

SEEDED_PLOT_COORDS: dict[str, tuple[float, float]] = {
    "greenridge-na-plots-hinjewadi-annexe": (18.5913, 73.7192),
    "devanahalli-biaapa-aero-meadows": (13.2473, 77.7126),
    "shadnagar-hmda-golden-oaks": (17.0717, 78.2044),
    "karjat-sahyadri-organic-farmhouse-land": (18.9107, 73.3235),
    "ecr-chennai-coastal-breeze-dtcp": (12.7897, 80.2496),
    "sanand-auda-tp-commercial-plot": (22.9912, 72.3788),
    "yeida-sector-18-authority-plot-jewar": (28.2584, 77.5960),
    "doddaballapura-fertile-agri-farmland": (13.3422, 77.5941),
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
                    latitude REAL NOT NULL DEFAULT 20.5937,
                    longitude REAL NOT NULL DEFAULT 78.9629,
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
                """
            )
            self._apply_migrations(conn)

    @staticmethod
    def _apply_migrations(conn: sqlite3.Connection) -> None:
        """Safely upgrade existing local SQLite databases without losing data."""
        plot_cols = {row["name"] for row in conn.execute("PRAGMA table_info(land_plots)").fetchall()}
        if "latitude" not in plot_cols:
            conn.execute("ALTER TABLE land_plots ADD COLUMN latitude REAL NOT NULL DEFAULT 20.5937")
        if "longitude" not in plot_cols:
            conn.execute("ALTER TABLE land_plots ADD COLUMN longitude REAL NOT NULL DEFAULT 78.9629")

        # Backfill accurate seeded plot coordinates if defaults are present
        for slug, (lat, lng) in SEEDED_PLOT_COORDS.items():
            conn.execute(
                "UPDATE land_plots SET latitude = ?, longitude = ? WHERE slug = ? AND (latitude = 20.5937 OR latitude IS NULL)",
                (lat, lng, slug),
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
        city: str = "Pune",
        state: str = "Maharashtra",
    ) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connection() as conn:
            resolved_agent_id = agent_id
            if role == "agent" and resolved_agent_id is None:
                # Create an associated agent directory profile for newly registered agents
                slug_base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "advisor"
                suffix = datetime.now(timezone.utc).strftime("%H%M%S%f")[:8]
                initials = "".join(part[0].upper() for part in name.split()[:2]) or "AG"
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
                        "Land Advisory Partner",
                        state.strip() or "Maharashtra",
                        city.strip() or "Pune",
                        json.dumps(["Residential Plots", "Title Due-Diligence", "NA Verification"]),
                        json.dumps(["English", "Hindi"]),
                        5,
                        18,
                        4.7,
                        "RERA Partner Onboarding",
                        phone.strip() or "+91 98000 00000",
                        email.strip().lower(),
                        f"BhoomiMitra partner advisor helping land buyers across {city}, {state} with title checks and site visits.",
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
        specialty: Optional[str] = None,
        q: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM agents WHERE 1=1"
        params: list[Any] = []
        if state:
            sql += " AND LOWER(state) = LOWER(?)"
            params.append(state.strip())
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
        sql += " ORDER BY p.is_featured DESC, p.verified_score DESC, p.id DESC"
        with self.connection() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [self._deserialize_plot(r) for r in rows if r is not None]  # type: ignore[misc]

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
            "Ownership Record Verified (7/12 / Patta / RTC)",
            "30-Year Encumbrance Certificate (EC)",
            f"Approval: {data.get('rera_id', 'In Review')}",
            "Physical Site Inspection Scheduled",
        ]
        default_lat, default_lng = DEFAULT_STATE_COORDS.get(str(data["state"]), (20.5937, 78.9629))
        lat = float(data["latitude"]) if data.get("latitude") is not None else default_lat
        lng = float(data["longitude"]) if data.get("longitude") is not None else default_lng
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
                    accent_theme, latitude, longitude, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    "teal",
                    lat,
                    lng,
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
            docs = int(conn.execute("SELECT COUNT(*) FROM document_analyses").fetchone()[0])
        return {
            "total_plots": plots,
            "total_agents": agents,
            "total_consultations": consultations,
            "total_states": states,
            "total_doc_scans": docs,
        }


db = Database()
