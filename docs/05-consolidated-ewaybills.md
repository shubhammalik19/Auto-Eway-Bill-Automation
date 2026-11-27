# Consolidated E-Way Bills — Date Range Sync

## Overview

Fetches Consolidated E-Way Bills from `https://ewaybillgst.gov.in/Reports/ConsReport.aspx?id=1` by splitting arbitrary date ranges into sequential 5-day inclusive batches, scraping all paginated `#ListgenMetable` rows via Async Playwright, and storing them in MySQL (`consolidated_eway_bills`).

## Database

Alembic migration `backend/migrations/versions/20261127_0003_create_consolidated_eway_bills.py` creates:
- `consolidated_eway_bills` (composite unique constraint `uq_cewb_account_number` on `(gst_account_id, cewb_number)`)
- `consolidated_sync_jobs`
- `consolidated_sync_batches` (persists per-batch status for retry/resume)

## Backend APIs

- `POST /api/consolidated-ewaybills/sync`
- `POST /api/consolidated-ewaybills/sync/{job_id}/cancel`
- `POST /api/consolidated-ewaybills/sync/{job_id}/retry`
- `GET /api/consolidated-ewaybills/sync/jobs`
- `GET /api/consolidated-ewaybills/sync/jobs/{job_id}`
- `GET /api/consolidated-ewaybills`

## Frontend

- `frontend/src/stores/consolidatedEwayBillStore.js`
- `frontend/src/pages/ConsolidatedEwayBills.vue`
- `frontend/src/services/consolidatedService.js`
- Separate sidebar menu item in `frontend/src/components/SidebarNav.vue`

