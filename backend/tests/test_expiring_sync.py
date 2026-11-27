from datetime import datetime, timedelta
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import openpyxl

from core.database import get_db
from main import app
from models.eway_bill import EwayBill, EwaySyncLog
from routers.auth import get_current_session
from services.ewaybill.expiring_sync import (
    IST,
    compute_validity_status,
    extract_pincode,
    parse_expiring_report_bytes,
    parse_indian_datetime,
)


def test_parse_csv_multiline_quoted_and_embedded_commas() -> None:
    csv_text = (
        '"EWB.No","Date","Generator ID","Supply Type","Doc. No","Doc. Date",'
        '"From GSTIN Info","To GSTIN Info","Status","Valid Untill","Source"\n'
        '"302356142695","14/10/2026 05:24 PM","05AAACG1376N1ZI","Outward","S051044010","13/10/2026",'
        '"05AAACG1376N1ZI, KANSAI NEROLAC\nDEHRADUN, UTTARAKHAND-248002",'
        '"05DMLPK7524K1ZO, KOTIYAL HARDWARE\nTEHRI, 249301","Active","27/11/2026 11:59 PM","Portal"\n'
        '"302356142695","14/10/2026 05:24 PM","05AAACG1376N1ZI","Outward","S051044010","13/10/2026",'
        '"05AAACG1376N1ZI, KANSAI NEROLAC","05DMLPK7524K1ZO, KOTIYAL","Active","28/11/2026","Portal"\n'
    )
    fmt, records, failed = parse_expiring_report_bytes(csv_text.encode("utf-8-sig"))
    assert fmt == "csv"
    assert failed == 0
    # Deduplicated by ewb_number within the same report
    assert len(records) == 1
    assert records[0]["ewb_number"] == "302356142695"
    assert records[0]["valid_until"].date().isoformat() == "2026-11-28"


def test_parse_html_excel_export_and_pincodes() -> None:
    html = b"""
    <html><body>
      <table id="ListOthtable">
        <tr>
          <th>EWB.No</th><th>Date</th><th>Generator ID</th><th>Supply Type</th>
          <th>Doc. No</th><th>Doc. Date</th><th>From GSTIN Info</th>
          <th>To GSTIN Info</th><th>Status</th><th>Valid Untill</th><th>Source</th>
        </tr>
        <tr>
          <td>851030378201</td><td>20/11/2026</td><td>88AHIPA7865L1Z1</td><td>Outward</td>
          <td>INV-99</td><td>20/11/2026</td>
          <td>05AAACG1376N1ZI - DEHRADUN 248002</td>
          <td>05DMLPK7524K1ZO - TEHRI 249301</td>
          <td>Active</td><td>27/11/2026</td><td>EWB</td>
        </tr>
      </table>
    </body></html>
    """
    fmt, records, failed = parse_expiring_report_bytes(html)
    assert fmt == "html"
    assert failed == 0
    assert len(records) == 1
    assert records[0]["from_pincode"] == "248002"
    assert records[0]["to_pincode"] == "249301"
    assert "DEHRADUN 248002" in records[0]["from_gstin_info"]


def test_parse_xlsx_export() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([
        "EWB.No", "Date", "Generator ID", "Supply Type", "Doc. No", "Doc. Date",
        "From GSTIN Info", "To GSTIN Info", "Status", "Valid Untill", "Source",
    ])
    ws.append([
        "870969509512", "21/11/2026", "GEN1", "Inward", "DOC-1", "21/11/2026",
        "FROM-110001", "TO-400001", "Active", "29/11/2026", "Portal",
    ])
    buf = io.BytesIO()
    wb.save(buf)
    fmt, records, failed = parse_expiring_report_bytes(buf.getvalue())
    assert fmt == "xlsx"
    assert failed == 0
    assert len(records) == 1
    assert records[0]["ewb_number"] == "870969509512"
    assert records[0]["from_pincode"] == "110001"
    assert records[0]["to_pincode"] == "400001"


def test_validity_status_asia_kolkata() -> None:
    now_ist = datetime(2026, 11, 27, 10, 0, tzinfo=IST)
    assert compute_validity_status(datetime(2026, 11, 26, 23, 59, tzinfo=IST), now_ist) == "expired"
    assert compute_validity_status(datetime(2026, 11, 27, 0, 0, tzinfo=IST), now_ist) == "expiring_today"
    assert compute_validity_status(datetime(2026, 11, 28, 0, 0, tzinfo=IST), now_ist) == "valid"
    assert extract_pincode("GSTIN 05AAACG1376N1ZI, Pin 248002") == "248002"
    assert parse_indian_datetime("27/11/2026").tzinfo == IST


def test_expiring_endpoints_with_mocked_session_and_db() -> None:
    fake_session = SimpleNamespace(session_id="sess-1", username="deepak@1939", gstin="88AHIPA7865L1Z1")
    now = datetime.now(IST)
    fake_log = EwaySyncLog(
        id=1,
        gst_account_id=1,
        sync_started_at=now,
        sync_completed_at=now,
        total_records=2,
        inserted_records=2,
        updated_records=0,
        failed_records=0,
        status="completed",
        file_format="csv",
    )
    fake_bill = EwayBill(
        id=10,
        gst_account_id=1,
        ewb_number="302356142695",
        ewb_date=now - timedelta(days=2),
        generator_id="05AAACG1376N1ZI",
        supply_type="Outward",
        doc_number="S051044010",
        doc_date=now - timedelta(days=2),
        from_gstin_info="DEHRADUN-248002",
        to_gstin_info="TEHRI-249301",
        from_pincode="248002",
        to_pincode="249301",
        status="Active",
        valid_until=now,
        source="Portal",
        first_synced_at=now,
        last_synced_at=now,
    )

    fake_db = MagicMock()
    app.dependency_overrides[get_current_session] = lambda: fake_session
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        with (
            patch("routers.ewaybills.expiring_sync_service.sync_expiring", new=AsyncMock(return_value=fake_log)),
            patch("routers.ewaybills.get_or_create_gst_account", new=AsyncMock(return_value=SimpleNamespace(id=1))),
        ):
            with TestClient(app) as client:
                sync_resp = client.post("/api/ewaybills/sync/expiring")
                assert sync_resp.status_code == 200
                assert sync_resp.json()["inserted_records"] == 2

        fake_db.scalar = AsyncMock(side_effect=[2, 1, 1, now])
        with patch("routers.ewaybills.get_or_create_gst_account", new=AsyncMock(return_value=SimpleNamespace(id=1))):
            with TestClient(app) as client:
                sum_resp = client.get("/api/ewaybills/summary")
                assert sum_resp.status_code == 200
                assert sum_resp.json()["total_records"] == 2

        fake_result = MagicMock()
        fake_result.scalar_one_or_none.return_value = fake_bill
        fake_db.execute = AsyncMock(return_value=fake_result)
        with patch("routers.ewaybills.get_or_create_gst_account", new=AsyncMock(return_value=SimpleNamespace(id=1))):
            with TestClient(app) as client:
                detail_resp = client.get("/api/ewaybills/10")
                assert detail_resp.status_code == 200
                assert detail_resp.json()["ewb_number"] == "302356142695"
    finally:
        app.dependency_overrides.clear()

