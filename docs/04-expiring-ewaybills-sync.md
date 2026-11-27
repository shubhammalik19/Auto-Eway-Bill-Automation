# Feature 02: Expiring E-Way Bills — Fetch, Parse and Sync

## Overview

Fetches the expiring E-Way Bills report from `https://ewaybillgst.gov.in/Reports/ConsReport_New.aspx` using the authenticated Playwright session, inspects and parses CSV, HTML-based Excel, or XLSX exports, stores records in MySQL (`eway_bills` and `eway_sync_logs`) with account-level isolation, and displays them in `ExpiringEwayBills.vue`.

## Database

Alembic migration `backend/migrations/versions/20261127_0002_create_eway_bills_and_sync_logs.py` creates:
- `eway_bills` with composite unique constraint `uq_eway_bills_account_ewb` on `(gst_account_id, ewb_number)`
- `eway_sync_logs` tracking `total_records`, `inserted_records`, `updated_records`, `failed_records`, `status`, and `file_format`

## Backend APIs

- `POST /api/ewaybills/sync/expiring` (concurrent sync guard per session + WebSocket progress on `/api/ws/expiring-sync`)
- `GET /api/ewaybills` (server-side pagination, search, portal status & `Asia/Kolkata` validity filters, sorting)
- `GET /api/ewaybills/summary`
- `GET /api/ewaybills/sync/history`
- `GET /api/ewaybills/{id}`

## Frontend

- `frontend/src/stores/ewayBillStore.js` (Pinia store)
- `frontend/src/pages/ExpiringEwayBills.vue` (Sync from Portal button, summary cards, filters, sortable paginated table, row selection, details modal, CSV export, live WebSocket progress)
- `frontend/src/components/SidebarNav.vue` (E-Way Bills section with **All E-Way Bills** and **Expiring E-Way Bills**)

