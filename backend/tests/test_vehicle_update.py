import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import openpyxl
import pytest

from core.database import get_db
from core.exceptions import AppException
from main import app
from models.vehicle_update import EwayVehicleUpdate
from routers.auth import get_current_session
from services.ewaybill.vehicle_update import (
    generate_template_bytes,
    parse_vehicle_import_file,
    validate_vehicle_rows,
    vehicle_update_service,
)


def test_validate_vehicle_rows_and_duplicates() -> None:
    rows = [
        {
            "ewb_number": "302356142695",
            "transport_mode": "Road",
            "vehicle_number": "UK07CA1174",
            "place_of_change": "DEHRADUN",
            "reason_code": "1",
            "trans_doc_no": "",
            "trans_doc_date": "",
        },
        {
            "ewb_number": "302356142695",  # duplicate
            "transport_mode": "Road",
            "vehicle_number": "",  # missing vehicle
            "place_of_change": "",  # missing place
            "reason_code": "",  # missing reason
            "trans_doc_no": "",
            "trans_doc_date": "invalid-date",
        },
    ]
    all_valid, validated = validate_vehicle_rows(rows)
    assert all_valid is False
    assert validated[0]["valid"] is True
    assert validated[0]["reason_label"] == "Due To Break Down"
    assert validated[1]["valid"] is False
    assert "Duplicate" in validated[1]["errors"]["ewb_number"]
    assert "vehicle_number" in validated[1]["errors"]
    assert "place_of_change" in validated[1]["errors"]
    assert "reason_code" in validated[1]["errors"]
    assert "trans_doc_date" in validated[1]["errors"]


def test_csv_and_xlsx_template_and_import() -> None:
    csv_bytes = generate_template_bytes("csv")
    assert b"E-Way Bill Number" in csv_bytes

    xlsx_bytes = generate_template_bytes("xlsx")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb.active
    ws.append(["302356142695", "Road", "UK07CA1174", "DEHRADUN", "Due To Transhipment", "DOC1", "27/11/2026"])
    buf = io.BytesIO()
    wb.save(buf)

    parsed = parse_vehicle_import_file("test.xlsx", buf.getvalue())
    assert len(parsed) == 1
    assert parsed[0]["ewb_number"] == "302356142695"
    assert parsed[0]["reason_code"] == "2"


def test_vehicle_preview_bulk_and_partial_success() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    fake_db = MagicMock()
    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    sample_rows = [
        {
            "ewb_number": "302356142695",
            "transport_mode": "Road",
            "vehicle_number": "UK07CA1174",
            "place_of_change": "DEHRADUN",
            "reason_code": "1",
        },
        {
            "ewb_number": "851030378201",
            "transport_mode": "Road",
            "vehicle_number": "UK07CA4068",
            "place_of_change": "HARIDWAR",
            "reason_code": "2",
        },
    ]

    mock_models = [
        EwayVehicleUpdate(
            id=1,
            bulk_operation_id="veh_abc123",
            gst_account_id=1,
            row_index=1,
            ewb_number="302356142695",
            transport_mode="Road",
            previous_vehicle="UK07CD3365",
            new_vehicle="UK07CA1174",
            place_of_change="DEHRADUN",
            reason_code="1",
            reason_label="Due To Break Down",
            execution_status="verified_success",
            portal_response="Vehicle updated successfully",
        ),
        EwayVehicleUpdate(
            id=2,
            bulk_operation_id="veh_abc123",
            gst_account_id=1,
            row_index=2,
            ewb_number="851030378201",
            transport_mode="Road",
            previous_vehicle=None,
            new_vehicle="UK07CA4068",
            place_of_change="HARIDWAR",
            reason_code="2",
            reason_label="Due To Transhipment",
            execution_status="failed",
            portal_response="E-Way Bill not found on portal.",
        ),
    ]

    try:
        with patch(
            "routers.vehicle_update.vehicle_update_service.execute_bulk_update",
            new=AsyncMock(return_value=("veh_abc123", mock_models)),
        ):
            with TestClient(app) as client:
                prev_resp = client.post("/api/vehicle-updates/preview", json={"rows": sample_rows})
                assert prev_resp.status_code == 200
                assert prev_resp.json()["all_valid"] is True

                unconfirmed = client.post(
                    "/api/vehicle-updates/bulk",
                    json={"confirmed": False, "rows": sample_rows},
                )
                assert unconfirmed.status_code == 400

                bulk_resp = client.post(
                    "/api/vehicle-updates/bulk",
                    json={"confirmed": True, "rows": sample_rows},
                )
                assert bulk_resp.status_code == 200
                data = bulk_resp.json()
                assert data["total"] == 2
                assert data["succeeded"] == 1
                assert data["failed"] == 1
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_vehicle_session_expiry_skips_remaining_rows() -> None:
    fake_session = SimpleNamespace(
        session_id="sess-exp",
        username="deepak@1939",
        gstin="88AHIPA7865L1Z1",
        page=MagicMock(),
    )
    fake_db = MagicMock()
    fake_db.commit = AsyncMock()
    fake_db.refresh = AsyncMock()
    fake_db.add = MagicMock()

    _, validated = validate_vehicle_rows(
        [
            {
                "ewb_number": "302356142695",
                "transport_mode": "Road",
                "vehicle_number": "UK07CA1174",
                "place_of_change": "DEHRADUN",
                "reason_code": "1",
            },
            {
                "ewb_number": "851030378201",
                "transport_mode": "Road",
                "vehicle_number": "UK07CA4068",
                "place_of_change": "HARIDWAR",
                "reason_code": "2",
            },
        ]
    )

    with (
        patch(
            "services.ewaybill.vehicle_update.get_or_create_gst_account",
            new=AsyncMock(return_value=SimpleNamespace(id=1)),
        ),
        patch(
            "services.ewaybill.vehicle_update.vehicle_update_service._fetch_portal_ewb_info",
            new=AsyncMock(side_effect=AppException("Session expired", 401, "SESSION_EXPIRED")),
        ),
        patch("services.ewaybill.vehicle_update.session_manager.close_session", new=AsyncMock()),
    ):
        try:
            await vehicle_update_service.execute_bulk_update(fake_session, fake_db, validated)
            assert False, "Expected AppException"
        except AppException as exc:
            assert exc.code == "SESSION_EXPIRED"
