# Assigned E-Way Bills — All States Bulk Sync

## Overview

Automates `https://ewaybillgst.gov.in/Reports/ConsReport_assignTrn.aspx` across all selected state groups (`#ctl00_ContentPlaceHolder1_ddl_gstinstcode`) and 5-day inclusive date batches, reusing the existing `eway_bills` master table with `(gst_account_id, ewb_number)` duplicate prevention.

## Database

Alembic migration `backend/migrations/versions/20261127_0004_create_assigned_sync_tables.py` creates:
- `assigned_sync_jobs`
- `assigned_sync_batches` (tracks `state_group_value`, `state_group_name`, `date_basis`, `batch_from_date`, `batch_to_date`, `status`, `records_fetched`, `records_inserted`, `records_updated`, `retry_count`, `error_message`)

## Backend APIs

- `GET /api/assigned-ewaybills/states`
- `POST /api/assigned-ewaybills/sync`
- `POST /api/assigned-ewaybills/sync/{job_id}/cancel`
- `POST /api/assigned-ewaybills/sync/{job_id}/resume`
- `GET /api/assigned-ewaybills/sync/jobs`
- `GET /api/assigned-ewaybills/sync/jobs/{job_id}`

## Frontend

- `frontend/src/pages/AssignedEwayBills.vue` (month shortcut, custom dates, EWB Date / Assign Date radio, state group multiselect with Select All, total planned searches, live WebSocket progress on `/api/ws/assigned-sync`, cancel, resume/retry, master listing, CSV export)
- `frontend/src/stores/ewayBillStore.js`
- `frontend/src/components/SidebarNav.vue` (**Assigned E-Way Bills** under **E-Way Bills**)

