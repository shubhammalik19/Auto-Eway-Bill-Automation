# EWayBill-AutoExtend

Production-ready E-Way Bill Automation platform built with **FastAPI**, **Async Playwright (Chromium)**, **MySQL (SQLAlchemy + Alembic)**, and **Vue 3 (Vite, Pinia, Vue Router, Axios)**.

## Documentation Index

- **Common Overview & Setup** (this file): [`docs/README.md`](./README.md)
- **Task 1 — Project Initialization & Architecture**: [`docs/01-project-initialization.md`](./01-project-initialization.md)
- **Task 2 — GST Portal Login & Session Management**: [`docs/02-gst-portal-login-and-session.md`](./02-gst-portal-login-and-session.md)
- **Task 3 — Bulk E-Way Bill Searcher**: [`docs/03-bulk-ewaybill-searcher.md`](./03-bulk-ewaybill-searcher.md)
- **Feature 02 — Expiring E-Way Bills Sync**: [`docs/04-expiring-ewaybills-sync.md`](./04-expiring-ewaybills-sync.md)
- **Feature 03 — Consolidated E-Way Bills Sync**: [`docs/05-consolidated-ewaybills.md`](./05-consolidated-ewaybills.md)
- **Feature 04 — Assigned E-Way Bills All-States Sync**: [`docs/06-assigned-ewaybills.md`](./06-assigned-ewaybills.md)
- **Feature 05 — Bulk Part-B Vehicle Update**: [`docs/07-bulk-part-b-vehicle-update.md`](./07-bulk-part-b-vehicle-update.md)
- **Feature 06 — Single & Bulk Consolidated EWB Generation**: [`docs/08-cewb-generation.md`](./08-cewb-generation.md)
- **Feature 07 — Bulk E-Way Bill Extension**: [`docs/09-bulk-ewaybill-extension.md`](./09-bulk-ewaybill-extension.md)
- **System Review & Architecture Reference**: [`docs/10-system-review-and-architecture.md`](./10-system-review-and-architecture.md)
- **Frontend CLI Reference**: [`docs/frontend-README.md`](./frontend-README.md)

## Project Structure

```text
EwayBill-AutoExtend/
├── backend/
│   ├── main.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic.ini
│   ├── migrations/
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   ├── rate_limit.py
│   │   └── security.py
│   ├── models/
│   │   ├── base.py
│   │   ├── account.py
│   │   └── session.py
│   ├── schemas/
│   │   ├── auth.py
│   │   └── health.py
│   ├── routers/
│   │   ├── auth.py
│   │   ├── health.py
│   │   └── ws.py
│   ├── services/
│   │   └── ewaybill/
│   │       ├── browser.py
│   │       ├── session.py
│   │       ├── login.py
│   │       ├── fetch.py
│   │       ├── print.py
│   │       ├── extend.py
│   │       └── vehicle_update.py
│   ├── utils/
│   ├── logs/
│   ├── storage/
│   └── tests/
├── frontend/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── router/
│   │   ├── stores/
│   │   ├── services/
│   │   ├── App.vue
│   │   └── main.js
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── README.md
│   ├── 01-project-initialization.md
│   ├── 02-gst-portal-login-and-session.md
│   └── frontend-README.md
├── legacy/
│   └── readExelAndExtendEway.py
└── .gitignore
```

## Prerequisites

- Python 3.12 + `uv`
- Node.js 20+ & `npm`
- MySQL / MariaDB server

## Backend Setup

1. Navigate to the `backend` directory:
   ```bash
   cd backend
   ```

2. Create a Python 3.12 virtual environment and install dependencies:
   ```bash
   uv venv --python 3.12
   uv pip install -r requirements.txt
   uv run --no-project playwright install chromium
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Update `.env` with your MySQL credentials (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, or `DB_UNIX_SOCKET` / `DATABASE_URL`) and a strong `SECRET_KEY`.

4. Create the MySQL database and run Alembic migrations:
   ```bash
   uv run alembic upgrade head
   ```

5. Start the FastAPI server:
   ```bash
   uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

6. Verify health check:
   ```bash
   curl http://localhost:8000/api/health
   ```

## Frontend Setup

1. Navigate to the `frontend` directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Start the Vite development server:
   ```bash
   npm run dev
   ```

4. Open the application at `http://localhost:5173`.

## Running Tests

```bash
cd backend
uv run pytest -v
```
