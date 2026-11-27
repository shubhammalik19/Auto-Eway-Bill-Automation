# EWayBill AutoExtend

Full-stack GST E-Way Bill automation platform built with **Vue 3**, **Nuxt UI**, **Tailwind CSS v4**, **RevoGrid**, **Pinia**, **FastAPI**, **Async Playwright (Chromium)**, and **MySQL / MariaDB**.

## Features

- **GST Portal Authentication & Session Management**:
  - Manual CAPTCHA login via Playwright (`Login.aspx`) with `HttpOnly` JWT session cookies.
  - Shared single Playwright Chromium browser with isolated contexts per session.
  - Encrypted `storage_state` persistence (`backend/storage/sessions/*.enc`) for restart recovery.
  - 30-day sliding session TTL (`ACCESS_TOKEN_EXPIRE_MINUTES=43200`) with background idle keep-alive (`PORTAL_KEEPALIVE_INTERVAL_SECONDS=600`).
- **E-Way Bill Master & Bulk Search**:
  - Fetch live Part-A, Part-B, vehicle history, and official single/bulk PDFs from `EBPrint.aspx`.
- **Expiring E-Way Bills Sync**:
  - Synchronize `ConsReport_New.aspx` into MySQL with expiry filters and one-click Bulk Extension launch.
- **Assigned E-Way Bills — All States Bulk Sync**:
  - Five-day sequential batch sync across selected state groups on `ConsReport_assignTrn.aspx`, with live WebSocket progress and resume support for incomplete batches.
- **Consolidated E-Way Bills (Sync & Generation)**:
  - Five-day date-range sync from `ConsReport.aspx?id=1`.
  - Single and grouped bulk CEWB generation on `TripSheetGeneration.aspx` with database-backed autocomplete and RevoGrid bulk editing.
- **Bulk Part-B Vehicle Update**:
  - Independent row-level updates on `Veh_upd.aspx` using RevoGrid, database-backed autocomplete, CSV/XLSX import, pre-submission validation, and post-update verification.
- **Bulk E-Way Bill Extension**:
  - Three-step wizard (Select & Fetch Print -> Prepare RevoGrid with Common Settings & Row Details Drawer -> Review, Confirm & Execute) with pre-filled consignor location, PIN-inferred state, and live WebSocket progress.
- **Unified Operations Log & Settings**:
  - Consolidated history across syncs, extensions, vehicle updates, and CEWB generation, plus dark/light mode and user preferences.

## Tech Stack

- **Frontend**: Vue 3 (`<script setup>`), Vite, Vue Router, Pinia, Axios, Nuxt UI (`@nuxt/ui`), Tailwind CSS v4, Lucide Icons (`@iconify-json/lucide`), RevoGrid (`@revolist/vue3-datagrid`), ESLint, Prettier.
- **Backend**: FastAPI, SQLAlchemy (Async), Alembic, PyMySQL / aiomysql, Async Playwright (Chromium), WebSockets, `uv`.
- **Database**: MySQL / MariaDB (`ewaybill_db`, 16 tables).

## Project Structure

```text
eway/
├── backend/
│   ├── core/            # Config, database, security, exceptions, logging
│   ├── models/          # SQLAlchemy ORM models
│   ├── schemas/         # Pydantic request/response schemas
│   ├── routers/         # FastAPI REST & WebSocket routers
│   ├── services/        # Playwright automation & business services
│   ├── alembic/         # Database migrations
│   ├── storage/         # Encrypted sessions, exports, PDFs, local dev user.json
│   └── tests/           # Pytest suite
├── frontend/
│   └── src/
│       ├── components/  # common/, tables/, dialogs/, business/, layout/
│       ├── composables/ # Shared Vue composables
│       ├── constants/   # Reason, mode, state, and status mappings
│       ├── layouts/     # AppLayout.vue, AuthLayout.vue
│       ├── pages/       # auth/, dashboard/, accounts/, ewaybills/, consolidated/, operations/, settings/
│       ├── router/      # Lazy-loaded SPA routes
│       ├── services/    # Centralized Axios client & WebSocket manager
│       ├── stores/      # Pinia domain stores
│       ├── styles/      # Design tokens, Nuxt UI theme, global & utility CSS
│       └── utils/       # Validators, formatters, CSV/XLSX spreadsheet parser
└── docs/                # Module-by-module & architecture documentation
```

## Quick Start

### 1. Backend Setup

```bash
cd backend
cp .env.example .env   # Configure DB credentials and SECRET_KEY
uv sync                # Or install from requirements.txt
uv run alembic upgrade head
uv run uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

> **Local Dev Login Defaults (Optional)**: In `APP_ENV=development` with `DEBUG=True`, `GET /api/auth/dev-defaults` reads `backend/storage/user.json` (see `backend/storage/user.example.json`) to pre-fill the login form. Do not commit `user.json`.

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev -- --port 5173
```

Open `http://localhost:5173`.

## Verification Commands

```bash
# Backend tests
cd backend && uv run pytest -v

# Frontend lint & production build
cd frontend && npm run lint && npm run build
```

## Documentation

See [docs/README.md](docs/README.md) and [docs/10-system-review-and-architecture.md](docs/10-system-review-and-architecture.md) for detailed module guides, API endpoints, and database schema documentation.

