# System Review & Complete Architecture Reference

## 1. Verification Summary

- **Database**: MariaDB `12.3.2` (`ewaybill_db`), Alembic head `20261127_0008 (head)` — all 16 tables created and verified.
- **Backend Tests**: `uv run pytest -v` — **32/32 passed**.
- **Frontend Build**: `npm run build` — **137 modules** compiled (`dist/`).

## 2. Database Tables (16 Tables in `ewaybill_db`)

| Table | Purpose |
|---|---|
| `gst_accounts` | GST portal accounts (`username`, `gstin`, `display_name`, `last_login_at`) |
| `portal_sessions` | Authenticated portal session audit log |
| `eway_bills` | Master E-Way Bills (`uq_eway_bills_account_ewb` on `gst_account_id`, `ewb_number`) |
| `eway_sync_logs` | Expiring E-Way Bill sync execution logs |
| `assigned_sync_jobs` | All-states Assigned E-Way Bill sync jobs |
| `assigned_sync_batches` | Per-state-group + 5-day date batch progress |
| `consolidated_eway_bills` | Master Consolidated E-Way Bills (`uq_cewb_account_number`) |
| `consolidated_sync_jobs` | Consolidated E-Way Bill date-range sync jobs |
| `consolidated_sync_batches` | Per 5-day batch progress for consolidated sync |
| `consolidated_eway_bill_details` | Individual EWBs linked to each Consolidated EWB |
| `cewb_generation_jobs` | Single & Bulk CEWB generation jobs |
| `cewb_generation_groups` | Per-group generation inputs, CEWB numbers, and status |
| `eway_vehicle_updates` | Bulk Part-B vehicle update rows grouped by `bulk_operation_id` |
| `eway_extension_jobs` | Bulk E-Way Bill extension jobs |
| `eway_bill_extensions` | Per-EWB extension inputs, previous/new validity, and verification status |
| `alembic_version` | Alembic migration version tracking |

## 3. Backend API Endpoints

### Health & WebSocket
- `GET /api/health` — API, MySQL, and Playwright status
- `WS /api/ws/{channel}` — Live progress (`bulk-search`, `expiring-sync`, `consolidated-sync`, `assigned-sync`, `vehicle-update`, `cewb-generation`, `extension`)

### Authentication & Session (`backend/routers/auth.py`)
- `POST /api/auth/init` — Initialize Playwright login context & CAPTCHA
- `POST /api/auth/captcha/refresh` — Reload CAPTCHA in same session
- `POST /api/auth/login` — Submit credentials + CAPTCHA, issue HttpOnly JWT on success
- `GET /api/auth/session` — Verify JWT & restore/check Playwright session
- `POST /api/auth/logout` — Close Playwright context & clear cookies

### E-Way Bills, Bulk Search, PDF & Expiring Sync (`backend/routers/ewaybills.py`)
- `POST /api/ewaybills/bulk-search` — Bulk search on `EBPrint.aspx?cal=1`
- `GET /api/ewaybills/{ewb_no}/pdf` — Single E-Way Bill PDF download
- `POST /api/ewaybills/bulk-pdf` — Bulk E-Way Bill PDFs ZIP download
- `POST /api/ewaybills/sync/expiring` — Sync expiring EWBs from `ConsReport_New.aspx`
- `GET /api/ewaybills` — Paginated, searchable, filterable, sortable master listing
- `GET /api/ewaybills/summary` — IST-based summary counts
- `GET /api/ewaybills/autocomplete` — EWB numbers, vehicles, and places for UI autocomplete
- `GET /api/ewaybills/sync/history` & `GET /api/ewaybills/{id}`

### Assigned E-Way Bills (`backend/routers/assigned.py`)
- `GET /api/assigned-ewaybills/states` — Dynamic state groups from `ConsReport_assignTrn.aspx`
- `POST /api/assigned-ewaybills/sync` — All-states 5-day batch sync
- `POST /api/assigned-ewaybills/sync/{job_id}/cancel`
- `POST /api/assigned-ewaybills/sync/{job_id}/resume`
- `GET /api/assigned-ewaybills/sync/jobs` & `GET /api/assigned-ewaybills/sync/jobs/{job_id}`

### Consolidated E-Way Bills (`backend/routers/consolidated.py` & `cewb_generation.py`)
- `POST /api/consolidated-ewaybills/sync`, `.../cancel`, `.../retry`, `GET .../sync/jobs`
- `GET /api/consolidated-ewaybills`
- `GET /api/consolidated-ewaybills/generation/states`, `.../template`, `POST .../import`
- `POST /api/consolidated-ewaybills/preview`, `.../generate`, `.../bulk-generate`, `GET .../generation-history`

### Part-B Vehicle Update (`backend/routers/vehicle_update.py`)
- `GET /api/vehicle-updates/template`, `POST /api/vehicle-updates/import`
- `POST /api/vehicle-updates/preview`, `POST /api/vehicle-updates/bulk`, `GET /api/vehicle-updates/history`

### Bulk Extension (`backend/routers/extension.py`)
- `POST /api/ewaybills/extension/prepare`, `.../validate`, `.../execute`
- `GET /api/ewaybills/extension/jobs`, `.../jobs/{id}`, `.../history`, `POST .../jobs/{id}/cancel`

## 4. Frontend Routes (`frontend/src/router/index.js`)

- `/login` — Split-screen portal login (`LoginPage.vue`)
- `/dashboard` — System health & overview (`DashboardPage.vue`)
- `/ewaybills` — Bulk Searcher & PDF/ZIP export (`EwayBillsPage.vue`)
- `/ewaybills/expiring` — Expiring E-Way Bills sync & listing (`ExpiringEwayBills.vue`)
- `/ewaybills/assigned` — All-States Assigned E-Way Bills sync (`AssignedEwayBills.vue`)
- `/ewaybills/extend` — Bulk E-Way Bill Extension workflow (`BulkExtension.vue`)
- `/consolidated-ewaybills` — Consolidated E-Way Bills date-range sync (`ConsolidatedEwayBills.vue`)
- `/consolidated-ewaybills/generate` — Single & Bulk CEWB Generation (`CewbGeneration.vue`)
- `/vehicle-update` — Excel-style Bulk Part-B Vehicle Update (`BulkVehicleUpdate.vue`)
- `/accounts` — GST Accounts placeholder (`AccountsPage.vue`)
- `/operations` — Operations Log placeholder (`OperationsPage.vue`)

