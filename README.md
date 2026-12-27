# BhoomiMitra — India Land Advisory & Verified Plot Platform

**BhoomiMitra** is a full-stack Python (**FastAPI + Jinja2 + HTMX + Tailwind CSS + Leaflet + SQLite**) platform for a real estate startup helping people choose and legally verify land in India.

## Key Features

- **Buyer & Agent Authentication (`/login`, `/register`, `/dashboard`, `/portal`)**:
  - Salted PBKDF2 password hashing and HTTP-only session cookies.
  - **Buyer Dashboard (`/dashboard`)**: Save/shortlist verified plots, track consultation statuses, and review past PDF document scans.
  - **Protected Agent Portal (`/portal`)**: Role-gated CRM for human land advisors to filter assigned/team leads, update lead status inline via HTMX, and publish geo-tagged verified land plots.
- **Interactive Leaflet Map & Verified Plots Marketplace (`/plots`, `/plots/{id}`)**:
  - Pan-India **Leaflet + OpenStreetMap** map with emerald price pins and popups that live-sync as HTMX filters change.
  - Dedicated parcel corridor map on each plot detail page with verification radius and Google Maps directions link.
  - Printable / Save-as-PDF **Legal Due-Diligence Report** (`/plots/{id}/report`) for any plot.
- **PDF Land Document & Legal Red-Flag Analyzer (`/documents`)**:
  - Upload `.pdf` or `.txt` land records (**7/12 Utara, 30-Year EC, Patta/RTC, NA Order, Sale Deed**) or paste text.
  - Extracts Survey/Plot numbers, RERA IDs, area mentions, and amounts; highlights positive legal signals, flags high-risk clauses (Class-2, GPA, bank lien/mortgage, litigation, FTL buffer, informal Gram Panchayat layout), and scores preliminary safety (`0–100`).
- **Verified Human Land Agents (`/agents`) & AI Land Advisor (`/advisor`)**:
  - Local RERA-registered land specialists across 6 Indian states + AI Land Advisor (works offline out-of-the-box and supports optional `OPENAI_API_KEY`).
- **India Land Buying Guides & Calculators (`/guides`)**:
  - Live unit converter (**Sq.Ft, Sq.Yd/Gaj, Sq.M, Guntha, Cent, Acre, Hectare, Bigha**) + state-wise stamp duty & registration estimator + browser-saved 7-step due-diligence checklist.

## Demo Login Credentials

- **Buyer Account**: `buyer@bhoomimitra.in` / `buyer123`
- **RERA Agent Account**: `rajesh@bhoomimitra.in` / `agent123` (or `meera@bhoomimitra.in` / `agent123`)

## Quick Start (Windows PowerShell)

```powershell
cd E:\workspace\BhoomiMitra
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

Open **http://127.0.0.1:8000** (Swagger API docs at **http://127.0.0.1:8000/docs**).

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
