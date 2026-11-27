from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from core.database import get_db
from core.exceptions import AppException
from main import app
from models.consolidated_eway_bill import (
    ConsolidatedEwayBill,
    ConsolidatedSyncBatch,
    ConsolidatedSyncJob,
)
from routers.auth import get_current_session
from services.ewaybill.consolidated_sync import (
    generate_date_batches,
    parse_consolidated_table_html,
)
from services.ewaybill.expiring_sync import IST


def test_generate_date_batches_month_boundary_and_leap_year() -> None:
    # Feb 2024 was a leap year (29 days)
    batches = generate_date_batches(date(2024, 2, 27), date(2024, 3, 5))
    assert batches == [
        (date(2024, 2, 27), date(2024, 3, 2)),
        (date(2024, 3, 3), date(2024, 3, 5)),
    ]

    # Single day
    assert generate_date_batches(date(2026, 11, 20), date(2026, 11, 20)) == [
        (date(2026, 11, 20), date(2026, 11, 20))
    ]


def test_generate_date_batches_rejects_reversed_and_future() -> None:
    with pytest.raises(AppException) as exc1:
        generate_date_batches(date(2026, 11, 10), date(2026, 11, 5))
    assert exc1.value.code == "INVALID_DATE_RANGE"

    with pytest.raises(AppException) as exc2:
        generate_date_batches(date(2026, 11, 1), date(2099, 1, 1))
    assert exc2.value.code == "FUTURE_DATE_NOT_ALLOWED"


def test_parse_consolidated_table_html() -> None:
    html = """
    <html><body>
      <div id="ListgenMetable_info">Showing 1 to 1 of 1 entries</div>
      <table id="ListgenMetable">
        <tbody>
          <tr>
            <td>8510303782 <span>26/11/2026 03:19 PM</span></td>
            <td>DEHRADUN<br/>UTTARAKHAND</td>
            <td>Road</td>
            <td>UK07CA1174</td>
            <td>Active</td>
          </tr>
        </tbody>
      </table>
    </body></html>
    """
    rows, total = parse_consolidated_table_html(html)
    assert total == 1
    assert len(rows) == 1
    assert rows[0]["cewb_number"] == "8510303782"
    assert rows[0]["from_place"] == "DEHRADUN"
    assert rows[0]["from_state"] == "UTTARAKHAND"
    assert rows[0]["transport_mode"] == "Road"
    assert rows[0]["vehicle_number"] == "UK07CA1174"
    assert rows[0]["status"] == "Active"
    assert rows[0]["cewb_date"] is not None


def test_consolidated_endpoints_with_mocked_session() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    now = datetime.now(IST)
    fake_job = ConsolidatedSyncJob(
        id=1,
        gst_account_id=1,
        range_from=date(2026, 11, 20),
        range_to=date(2026, 11, 26),
        status="completed",
        total_batches=2,
        completed_batches=2,
        failed_batches=0,
        total_fetched=3,
        inserted_records=3,
        updated_records=0,
        started_at=now,
        completed_at=now,
    )
    fake_batch = ConsolidatedSyncBatch(
        id=1,
        job_id=1,
        batch_index=1,
        batch_from_date=date(2026, 11, 20),
        batch_to_date=date(2026, 11, 24),
        status="completed",
        attempts=1,
        portal_record_count=3,
        fetched_count=3,
        inserted_count=3,
        updated_count=0,
        completed_at=now,
    )

    fake_db = MagicMock()
    batch_res = MagicMock()
    batch_res.scalars.return_value.all.return_value = [fake_batch]
    fake_db.execute = AsyncMock(return_value=batch_res)

    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with (
            patch(
                "routers.consolidated.consolidated_sync_service.start_sync",
                new=AsyncMock(return_value=fake_job),
            ),
            patch(
                "routers.consolidated.get_or_create_gst_account",
                new=AsyncMock(return_value=SimpleNamespace(id=1)),
            ),
        ):
            with TestClient(app) as client:
                resp = client.post(
                    "/api/consolidated-ewaybills/sync",
                    json={"from_date": "2026-11-20", "to_date": "2026-11-26"},
                )
                assert resp.status_code == 200
                data = resp.json()
                assert data["total_batches"] == 2
                assert len(data["batches"]) == 1

                cancel_resp = client.post("/api/consolidated-ewaybills/sync/1/cancel")
                assert cancel_resp.status_code == 200
                assert cancel_resp.json()["cancelled"] is True
    finally:
        app.dependency_overrides.clear()

