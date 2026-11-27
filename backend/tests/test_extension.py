from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from core.database import get_db
from main import app
from models.extension import EwayBillExtension, EwayExtensionJob
from routers.auth import get_current_session
from services.ewaybill.expiring_sync import IST
from services.ewaybill.extend import validate_extension_rows


def test_validate_extension_rows_and_duplicates() -> None:
    rows = [
        {
            "ewb_number": "302356142695",
            "existing_validity": "27/11/2026",
            "vehicle_number": "UK07CA1174",
            "current_place": "DEHRADUN",
            "current_pincode": "248002",
            "current_state": "UTTARAKHAND",
            "remaining_distance": 120,
            "reason_code": "4",
            "remarks": "Transhipment at hub",
        },
        {
            "ewb_number": "302356142695",  # duplicate
            "vehicle_number": "UK07CA1174",
            "current_place": "",
            "current_pincode": "123",
            "current_state": "",
            "remaining_distance": 0,
            "reason_code": "77",  # invalid reason
            "remarks": "",
        },
    ]
    all_valid, summary = validate_extension_rows(rows)
    assert all_valid is False
    assert summary["eligible_count"] == 1
    assert summary["ineligible_count"] == 1
    assert "Duplicate" in summary["rows"][1]["errors"]["ewb_number"]
    assert "reason_code" in summary["rows"][1]["errors"]
    assert "UK07CA1174" in summary["vehicle_groups"]


def test_extension_endpoints_mocked() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    now = datetime.now(IST)
    fake_job = EwayExtensionJob(
        id=1,
        gst_account_id=1,
        status="completed",
        total_records=1,
        succeeded_records=1,
        failed_records=0,
        skipped_records=0,
        started_at=now,
        completed_at=now,
    )
    fake_item = EwayBillExtension(
        id=1,
        job_id=1,
        gst_account_id=1,
        ewb_number="302356142695",
        previous_validity="27/11/2026",
        new_validity="28/11/2026",
        previous_vehicle="UK07CA1174",
        requested_vehicle="UK07CA1174",
        current_place="DEHRADUN",
        current_pincode="248002",
        current_state="UTTARAKHAND",
        remaining_distance=120,
        reason_code="4",
        reason_label="Transhipment",
        remarks="Transhipment at hub",
        consignment_status="In Transit",
        transit_type="Road",
        transport_mode="Road",
        vehicle_type="Regular",
        execution_status="verified_success",
        portal_response="Extended successfully",
        verified_at=now,
    )

    fake_db = MagicMock()
    res_mock = MagicMock()
    res_mock.scalars.return_value.all.return_value = [fake_item]
    fake_db.execute = AsyncMock(return_value=res_mock)

    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    sample_row = {
        "ewb_number": "302356142695",
        "existing_validity": "27/11/2026",
        "vehicle_number": "UK07CA1174",
        "current_place": "DEHRADUN",
        "current_pincode": "248002",
        "current_state": "UTTARAKHAND",
        "remaining_distance": 120,
        "reason_code": "4",
        "remarks": "Transhipment at hub",
    }

    try:
        with (
            patch(
                "routers.extension.extend_service.prepare_rows",
                new=AsyncMock(return_value=[{"ewb_number": "302356142695", "found": True}]),
            ),
            patch(
                "routers.extension.extend_service.execute_extensions",
                new=AsyncMock(return_value=(fake_job, [fake_item])),
            ),
        ):
            with TestClient(app) as client:
                prep = client.post(
                    "/api/ewaybills/extension/prepare",
                    json={"ewb_numbers": ["302356142695"]},
                )
                assert prep.status_code == 200
                assert prep.json()["rows"][0]["found"] is True

                val = client.post("/api/ewaybills/extension/validate", json={"rows": [sample_row]})
                assert val.status_code == 200
                assert val.json()["eligible_count"] == 1

                unconf = client.post(
                    "/api/ewaybills/extension/execute",
                    json={"confirmed": False, "rows": [sample_row]},
                )
                assert unconf.status_code == 400

                exe = client.post(
                    "/api/ewaybills/extension/execute",
                    json={"confirmed": True, "rows": [sample_row]},
                )
                assert exe.status_code == 200
                assert exe.json()["items"][0]["new_validity"] == "28/11/2026"

                cancel = client.post("/api/ewaybills/extension/jobs/1/cancel")
                assert cancel.status_code == 200
                assert cancel.json()["cancelled"] is True
    finally:
        app.dependency_overrides.clear()

