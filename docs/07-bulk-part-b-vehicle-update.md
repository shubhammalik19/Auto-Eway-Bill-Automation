# Bulk Part-B Vehicle Update

## Overview

Excel-style editable data grid for bulk Part-B vehicle updates (`Road` mode initially) against `https://ewaybillgst.gov.in/VehicleInformation/Veh_upd.aspx`, with pre-submission verification, post-submission portal history verification, and MySQL audit logging in `eway_vehicle_updates`.

## Database

Alembic migration `backend/migrations/versions/20261127_0006_create_eway_vehicle_updates.py` creates `eway_vehicle_updates` grouped by `bulk_operation_id` and isolated by `gst_account_id`.

## Backend APIs

- `GET /api/vehicle-updates/template?format=csv|xlsx`
- `POST /api/vehicle-updates/import`
- `POST /api/vehicle-updates/preview`
- `POST /api/vehicle-updates/bulk`
- `GET /api/vehicle-updates/history`

## Frontend

- `frontend/src/components/EditableVehicleGrid.vue` (11 columns, keyboard navigation, multi-cell TSV clipboard paste/copy, fill-down, row selection fill, duplicate & invalid cell highlighting)
- `frontend/src/pages/BulkVehicleUpdate.vue` (CSV/XLSX templates & upload, preview confirmation modal, live WebSocket progress on `/api/ws/vehicle-update`, export successful/failed CSV)
- `frontend/src/stores/vehicleUpdateStore.js`

