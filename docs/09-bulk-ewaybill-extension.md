# Bulk E-Way Bill Extension

## Overview

Complete user-reviewed Bulk E-Way Bill Extension workflow targeting `https://ewaybillgst.gov.in/BillGeneration/EwbExtension.aspx`, reusing expiring E-Way Bill sync, Print API (`EBPrint.aspx?cal=1`) pre/post verification, and MySQL master storage.

## Database

Alembic migration `backend/migrations/versions/20261127_0008_create_eway_extension_tables.py` creates:
- `eway_extension_jobs`
- `eway_bill_extensions` (maintains original values, requested values, confirmed results, `previous_validity`, `new_validity`, and `portal_response`)

## Backend APIs

- `POST /api/ewaybills/extension/prepare`
- `POST /api/ewaybills/extension/validate`
- `POST /api/ewaybills/extension/execute`
- `GET /api/ewaybills/extension/jobs`
- `GET /api/ewaybills/extension/jobs/{id}`
- `GET /api/ewaybills/extension/history`
- `POST /api/ewaybills/extension/jobs/{id}/cancel`

## Frontend

- `frontend/src/pages/BulkExtension.vue`
- `frontend/src/components/ExtensionSettingsModal.vue`
- `frontend/src/stores/extensionStore.js`
- `frontend/src/services/extensionService.js`

