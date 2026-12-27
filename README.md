# BhoomiMitra — Gaya & Bihar Verified Plots & Land Advisory Platform

**BhoomiMitra** is a full-stack Python (**FastAPI + Jinja2 + HTMX + Tailwind CSS + Leaflet + SQLite**) real estate platform focused on **Gaya, Bodh Gaya, and Bihar**, designed with a clean **99acres-inspired Trust Blue** interface.

## Default Homepage Preview

![BhoomiMitra Gaya & Bihar Default Homepage](docs/homepage.png)

## Key Features

- **Gaya & Bihar Verified Plots & Corridor Map (`/plots`, `/plots/{id}`)**:
  - Focused on **Bodh Gaya / Domuhan, Gaya Airport / Cherki Road, Chandauti / Tekari Road, Manpur, Dobhi NH-19 / IMC Gaya**, plus **Patna (Bihta)** and **Rajgir (Nalanda)**.
  - Granular 99acres-style filters: Bihar Corridor, Land Type, Budget, Facing, Min Area, Possession, Seller Type, Corner Plot, Gated Layout, Boundary Wall, Bank Loan Approved, and Sort By — live-synced with Leaflet map pins.
  - Plot detail insights: **5-Year Locality Price Trends**, **Locality Ratings & Pros/Cons**, **Nearby Landmarks**, **Plot Loan EMI Calculator**, and printable **Legal Due-Diligence PDF Report** (`/plots/{id}/report`).
- **Side-by-Side Plot Comparison (`/compare`)**:
  - Floating compare tray on `/plots` and full comparison matrix for up to 4 plots.
- **Post Your Land Free (`/post-land`)**:
  - Landowners and Bihar developers can submit parcels for free Jamabandi/EC verification, flowing straight into the **Advisor Portal** (`/portal`).
- **Bihar Jamabandi & Khatiyan PDF Analyzer (`/documents`)**:
  - Upload `.pdf` or `.txt` land records (**Bihar Bhumi Jamabandi Register-II, CS/RS Khatiyan, LPC, Gaya Registry EC, Kewala**) to extract Khata/Khesra/BRERA IDs and flag **Gair Mazarua Aam/Khas, Bhoodan, GPA, missing Jamabandi, mortgage, and litigation** risks.
- **Bihar RERA Human Land Advisors (`/advisors`) & AI Land Advisor (`/advisor`)**:
  - Local Gaya & Bihar Land Advisors (Hindi / Magahi / English) + Bihar-aware AI Land Advisor (offline ready + optional `OPENAI_API_KEY`).
- **Bihar Land Calculators & Guides (`/guides`)**:
  - **Katha (Gaya/Patna), Decimal (Dismil), Dhur, Bigha, Sq.Ft & Acre** converter + **Bihar MVR Stamp Duty** estimator + **Plot Loan EMI Calculator** + 7-step **Bihar & Gaya Due-Diligence Checklist**.
- **Buyer Dashboard (`/dashboard`) & Advisor Portal (`/portal`)**:
  - Buyers track shortlisted plots, saved search alerts, consultations, and PDF scans; Land Advisors manage buyer leads, landowner submissions, and publish geo-tagged plots.

## Demo Login Credentials

- **Buyer Account**: `buyer@bhoomimitra.in` / `buyer123`
- **Gaya Land Advisor Account**: `rajeshwar@bhoomimitra.in` / `advisor123` (or `priya@bhoomimitra.in` / `advisor123`)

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
