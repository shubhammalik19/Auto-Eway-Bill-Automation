from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from core.database import get_db
from main import app
from models.consolidated_eway_bill import CewbGenerationGroup, CewbGenerationJob
from routers.auth import get_current_session
from services.ewaybill.cewb_generation import group_and_validate_rows
from services.ewaybill.expiring_sync import IST


def test_group_and_validate_rows_strict_grouping_and_duplicates() -> None:
    rows = [
        {
            "group_id": "G1",
            "transport_mode": "Road",
            "from_state": "05",
            "from_place": "DEHRADUN",
            "vehicle_number": "UK07CA1174",
            "ewb_number": "302356142695",
        },
        {
            "group_id": "G2",  # Same vehicle, different group_id -> must NOT auto-merge
            "transport_mode": "Road",
            "from_state": "05",
            "from_place": "DEHRADUN",
            "vehicle_number": "UK07CA1174",
            "ewb_number": "302356142695",  # cross-group duplicate warning
        },
    ]
    all_valid, groups, global_warnings = group_and_validate_rows(rows)
    assert all_valid is True
    assert len(groups) == 2
    assert len(global_warnings) == 1
    assert "multiple groups" in global_warnings[0]

    # Within-group duplicate & inconsistent transport details must fail
    bad_rows = [
        rows[0],
        {
            "group_id": "G1",
            "transport_mode": "Road",
            "from_state": "05",
            "from_place": "HARIDWAR",  # inconsistent place
            "vehicle_number": "UK07CA1174",
            "ewb_number": "302356142695",  # within-group duplicate
        },
    ]
    bad_valid, bad_groups, _ = group_and_validate_rows(bad_rows)
    assert bad_valid is False
    assert len(bad_groups[0]["errors"]) >= 2


def test_cewb_preview_generate_and_bulk_mocked() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    now = datetime.now(IST)
    fake_job = CewbGenerationJob(
        id=1,
        gst_account_id=1,
        mode="single",
        status="completed",
        total_groups=1,
        succeeded_groups=1,
        failed_groups=0,
        started_at=now,
        completed_at=now,
    )
    fake_group = CewbGenerationGroup(
        id=1,
        job_id=1,
        gst_account_id=1,
        group_id="G1",
        transport_mode="Road",
        from_state_code="05",
        from_state_name="UTTARAKHAND",
        from_place="DEHRADUN",
        vehicle_number="UK07CA1174",
        ewb_numbers_json='["302356142695"]',
        execution_status="verified_success",
        generated_cewb_number="8510303782",
        portal_response="Consolidated E-Way Bill generated.",
        verified_at=now,
    )
    fake_db = MagicMock()
    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    sample_rows = [
        {
            "group_id": "G1",
            "transport_mode": "Road",
            "from_state": "05",
            "from_place": "DEHRADUN",
            "vehicle_number": "UK07CA1174",
            "ewb_number": "302356142695",
        }
    ]
    mock_preview = [
        {
            "group_id": "G1",
            "vehicle_warning": None,
            "all_ewbs_valid": True,
            "ewb_details": [
                {
                    "ewb_number": "302356142695",
                    "ewb_date": "14/10/2026",
                    "generated_by": "05AAACG1376N1ZI",
                    "invoice_number": "S051044010",
                    "invoice_date": "13/10/2026",
                    "invoice_amount": "2051",
                    "source_place": "DEHRADUN",
                    "valid_until": "27/11/2026",
                    "valid": True,
                    "validation_status": "Valid",
                }
            ],
        }
    ]
    res_mock = MagicMock()
    res_mock.scalars.return_value.all.return_value = [fake_group]
    fake_db.execute = AsyncMock(return_value=res_mock)

    try:
        with (
            patch(
                "routers.cewb_generation.cewb_generation_service.preview_groups",
                new=AsyncMock(return_value=mock_preview),
            ),
            patch(
                "routers.cewb_generation.cewb_generation_service.execute_generation",
                new=AsyncMock(return_value=(fake_job, [fake_group])),
            ),
        ):
            with TestClient(app) as client:
                prev = client.post(
                    "/api/consolidated-ewaybills/preview",
                    json={"rows": sample_rows, "lookup_portal": True},
                )
                assert prev.status_code == 200
                assert prev.json()["all_valid"] is True

                unconf = client.post(
                    "/api/consolidated-ewaybills/generate",
                    json={"confirmed": False, "rows": sample_rows},
                )
                assert unconf.status_code == 400

                gen = client.post(
                    "/api/consolidated-ewaybills/bulk-generate",
                    json={"confirmed": True, "rows": sample_rows},
                )
                assert gen.status_code == 200
                assert gen.json()["groups"][0]["generated_cewb_number"] == "8510303782"
    finally:
        app.dependency_overrides.clear()

