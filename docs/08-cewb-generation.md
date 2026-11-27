# Single & Bulk Consolidated E-Way Bill Generation

## Overview

Automates `https://ewaybillgst.gov.in/TripSheet/TripSheetGeneration.aspx` for Single and Bulk Consolidated E-Way Bill (CEWB) generation (`Road` mode initially), with portal EWB lookup (`Tab` -> `GetEwayBillData`), preview confirmation, vehicle warning confirmation, and MySQL persistence.

## Database

Alembic migration `backend/migrations/versions/20261127_0007_create_cewb_generation_tables.py` creates:
- `consolidated_eway_bill_details`
- `cewb_generation_jobs`
- `cewb_generation_groups`

## Backend APIs

- `GET /api/consolidated-ewaybills/generation/states`
- `GET /api/consolidated-ewaybills/generation/template?format=csv|xlsx`
- `POST /api/consolidated-ewaybills/generation/import`
- `POST /api/consolidated-ewaybills/preview`
- `POST /api/consolidated-ewaybills/generate`
- `POST /api/consolidated-ewaybills/bulk-generate`
- `GET /api/consolidated-ewaybills/generation-history`

## Frontend

- `frontend/src/pages/CewbGeneration.vue` (Single & Bulk tabs, master EWB picker, preview modal, vehicle warning confirmation, generation history)
- `frontend/src/components/EditableCewbGrid.vue`
- `frontend/src/stores/cewbGenerationStore.js`

