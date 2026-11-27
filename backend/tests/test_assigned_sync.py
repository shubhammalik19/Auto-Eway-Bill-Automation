from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from core.database import get_db
from main import app
from models.assigned_sync import AssignedSyncBatch, AssignedSyncJob
from models.eway_bill import EwayBill
from routers.auth import get_current_session
from services.ewaybill.assigned_sync import assigned_sync_service
from services.ewaybill.expiring_sync import IST, upsert_eway_bills


def test_assigned_endpoints_and_state_coverage() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    now = datetime.now(IST)
    fake_states = [
        {"value": "05", "name": "UTTARAKHAND"},
        {"value": "07", "name": "DELHI"},
    ]
    fake_job = AssignedSyncJob(
        id=1,
        gst_account_id=1,
        date_basis="assign_date",
        range_from=date(2026, 11, 1),
        range_to=date(2026, 11, 7),
        status="completed",
        total_batches=4,  # 2 states x 2 5-day batches
        completed_batches=4,
        failed_batches=0,
        total_fetched=5,
        records_inserted=4,
        records_updated=1,
        started_at=now,
        completed_at=now,
    )
    fake_batches = [
        AssignedSyncBatch(
            id=i,
            sync_job_id=1,
            batch_index=i,
            state_group_value="05" if i <= 2 else "07",
            state_group_name="UTTARAKHAND" if i <= 2 else "DELHI",
            date_basis="assign_date",
            batch_from_date=date(2026, 11, 1) if i % 2 == 1 else date(2026, 11, 6),
            batch_to_date=date(2026, 11, 5) if i % 2 == 1 else date(2026, 11, 7),
            status="completed",
            records_fetched=1,
            records_inserted=1,
            records_updated=0,
            retry_count=0,
            started_at=now,
            completed_at=now,
        )
        for i in range(1, 5)
    ]

    fake_db = MagicMock()
    batch_res = MagicMock()
    batch_res.scalars.return_value.all.return_value = fake_batches
    fake_db.execute = AsyncMock(return_value=batch_res)

    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with (
            patch(
                "routers.assigned.assigned_sync_service.fetch_state_groups",
                new=AsyncMock(return_value=fake_states),
            ),
            patch(
                "routers.assigned.assigned_sync_service.start_sync",
                new=AsyncMock(return_value=fake_job),
            ),
            patch(
                "routers.assigned.assigned_sync_service.resume_or_retry_job",
                new=AsyncMock(return_value=fake_job),
            ),
        ):
            with TestClient(app) as client:
                s_resp = client.get("/api/assigned-ewaybills/states")
                assert s_resp.status_code == 200
                assert len(s_resp.json()) == 2

                sync_resp = client.post(
                    "/api/assigned-ewaybills/sync",
                    json={
                        "from_date": "2026-11-01",
                        "to_date": "2026-11-07",
                        "date_basis": "assign_date",
                        "state_groups": fake_states,
                    },
                )
                assert sync_resp.status_code == 200
                data = sync_resp.json()
                assert data["total_batches"] == 4
                assert len(data["batches"]) == 4

                cancel_resp = client.post("/api/assigned-ewaybills/sync/1/cancel")
                assert cancel_resp.status_code == 200
                assert cancel_resp.json()["cancelled"] is True

                resume_resp = client.post("/api/assigned-ewaybills/sync/1/resume")
                assert resume_resp.status_code == 200
                assert resume_resp.json()["status"] == "completed"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_upsert_eway_bills_preserves_source_and_prevents_duplicates() -> None:
    now = datetime.now(IST)
    existing = EwayBill(
        id=1,
        gst_account_id=7,
        ewb_number="302356142695",
        status="Active",
        source="Portal",
        first_synced_at=now,
        last_synced_at=now,
    )
    fake_db = MagicMock()
    res = MagicMock()
    res.scalars.return_value.all.return_value = [existing]
    fake_db.execute = AsyncMock(return_value=res)
    fake_db.add = MagicMock()

    records = [
        {"ewb_number": "302356142695", "status": "Active", "source": "EWB"},
        {"ewb_number": "851030378201", "status": "Active", "source": "Portal"},
    ]
    inserted, updated = await upsert_eway_bills(fake_db, 7, records)
    assert inserted == 1
    assert updated == 1
    # Portal source is preserved from the report, never overwritten with state group
    assert existing.source == "EWB"
