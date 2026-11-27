"""Bulk Part-B Vehicle Update service with pre/post portal verification."""

import asyncio
import csv
from datetime import datetime, timezone
import io
import logging
import re
import secrets
from typing import Any, Dict, List, Optional, Tuple

from fastapi import status
import openpyxl
from playwright.async_api import Dialog, Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import AppException
from models.eway_bill import EwayBill
from models.vehicle_update import EwayVehicleUpdate
from routers.ws import ws_manager
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.fetch import EBPRINT_URL, parse_ebprint_html
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

VEH_UPD_URL = "https://ewaybillgst.gov.in/VehicleInformation/Veh_upd.aspx"

REASON_MAP: Dict[str, str] = {
    "1": "Due To Break Down",
    "2": "Due To Transhipment",
    "3": "Others",
}

REASON_REVERSE_MAP: Dict[str, str] = {
    "1": "1",
    "due to break down": "1",
    "breakdown": "1",
    "2": "2",
    "due to transhipment": "2",
    "transhipment": "2",
    "3": "3",
    "others": "3",
    "other": "3",
}

TEMPLATE_HEADERS = [
    "E-Way Bill Number",
    "Transport Mode",
    "Vehicle Number",
    "Place of Change",
    "Reason",
    "Transport Document Number",
    "Transport Document Date",
]


def normalize_reason_code(raw_reason: Optional[str]) -> str:
    val = (raw_reason or "").strip().lower()
    if val in REASON_REVERSE_MAP:
        return REASON_REVERSE_MAP[val]
    for code, label in REASON_MAP.items():
        if val.startswith(f"{code} ") or val.startswith(f"{code}-"):
            return code
    return ""


def validate_vehicle_rows(rows: List[Dict[str, Any]]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Validate each row independently and flag duplicate 12-digit EWB numbers."""
    seen_ewbs: Dict[str, int] = {}
    validated: List[Dict[str, Any]] = []
    all_valid = True

    for idx, row in enumerate(rows, start=1):
        ewb = re.sub(r"\D", "", str(row.get("ewb_number") or ""))
        mode = (str(row.get("transport_mode") or "Road")).strip() or "Road"
        veh = re.sub(r"[\s-]+", "", str(row.get("vehicle_number") or "")).upper()
        place = str(row.get("place_of_change") or "").strip()
        reason_code = normalize_reason_code(str(row.get("reason_code") or ""))
        doc_no = str(row.get("trans_doc_no") or "").strip()
        doc_date = str(row.get("trans_doc_date") or "").strip()

        errors: Dict[str, str] = {}
        if not re.fullmatch(r"\d{12}", ewb):
            errors["ewb_number"] = "E-Way Bill number must be exactly 12 digits."
        elif ewb in seen_ewbs:
            errors["ewb_number"] = f"Duplicate E-Way Bill number (same as row {seen_ewbs[ewb]})."
        else:
            seen_ewbs[ewb] = idx

        if mode != "Road":
            errors["transport_mode"] = "Only Road transport mode is supported initially."

        if mode == "Road" and not re.fullmatch(r"[A-Z0-9]{4,15}", veh):
            errors["vehicle_number"] = "Valid Vehicle Number is required for Road."

        if not place:
            errors["place_of_change"] = "Place of Change is required."

        if reason_code not in REASON_MAP:
            errors["reason_code"] = "Reason is required (1, 2, or 3)."

        if doc_date:
            try:
                datetime.strptime(doc_date, "%d/%m/%Y")
            except ValueError:
                errors["trans_doc_date"] = "Transport Document Date must be DD/MM/YYYY."
            if not doc_no:
                errors["trans_doc_no"] = "Transport Document Number is required when Date is provided."

        if errors:
            all_valid = False

        validated.append(
            {
                "row_index": idx,
                "ewb_number": ewb,
                "transport_mode": mode,
                "vehicle_number": veh,
                "place_of_change": place,
                "reason_code": reason_code,
                "reason_label": REASON_MAP.get(reason_code, ""),
                "trans_doc_no": doc_no,
                "trans_doc_date": doc_date,
                "valid": len(errors) == 0,
                "errors": errors,
            }
        )

    return all_valid, validated


def generate_template_bytes(fmt: str) -> bytes:
    """Generate CSV or XLSX template for Bulk Part-B Vehicle Update."""
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "VehicleUpdate"
        ws.append(TEMPLATE_HEADERS)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    buf_str = io.StringIO()
    writer = csv.writer(buf_str)
    writer.writerow(TEMPLATE_HEADERS)
    return buf_str.getvalue().encode("utf-8-sig")


def parse_vehicle_import_file(filename: str, raw_bytes: bytes) -> List[Dict[str, Any]]:
    """Parse uploaded CSV or XLSX file into editable vehicle grid rows."""
    lower = (filename or "").lower()
    rows: List[List[Any]] = []

    if lower.endswith(".xlsx") or raw_bytes.lstrip().startswith(b"PK\x03\x04"):
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
    else:
        text = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw_bytes.decode("utf-8", errors="replace")
        rows = [r for r in csv.reader(io.StringIO(text, newline=""))]

    if not rows:
        return []

    header_map = {
        "e way bill number": "ewb_number",
        "ewb number": "ewb_number",
        "ewb no": "ewb_number",
        "transport mode": "transport_mode",
        "mode": "transport_mode",
        "vehicle number": "vehicle_number",
        "vehicle no": "vehicle_number",
        "place of change": "place_of_change",
        "place": "place_of_change",
        "reason": "reason_code",
        "transport document number": "trans_doc_no",
        "trans doc no": "trans_doc_no",
        "transport document date": "trans_doc_date",
        "trans doc date": "trans_doc_date",
    }

    col_idx: Dict[int, str] = {}
    start_row = 0
    for i, cell in enumerate(rows[0]):
        norm = re.sub(r"[^a-z0-9]+", " ", str(cell or "").lower()).strip()
        if norm in header_map:
            col_idx[i] = header_map[norm]
    if col_idx:
        start_row = 1
    else:
        col_idx = {
            0: "ewb_number",
            1: "transport_mode",
            2: "vehicle_number",
            3: "place_of_change",
            4: "reason_code",
            5: "trans_doc_no",
            6: "trans_doc_date",
        }

    parsed: List[Dict[str, Any]] = []
    for raw_row in rows[start_row:]:
        if not any(str(c or "").strip() for c in raw_row):
            continue
        item = {
            "ewb_number": "",
            "transport_mode": "Road",
            "vehicle_number": "",
            "place_of_change": "",
            "reason_code": "",
            "trans_doc_no": "",
            "trans_doc_date": "",
        }
        for idx, field in col_idx.items():
            if idx < len(raw_row) and raw_row[idx] is not None:
                val = str(raw_row[idx]).strip()
                if field == "reason_code":
                    item[field] = normalize_reason_code(val)
                elif field == "transport_mode" and not val:
                    item[field] = "Road"
                else:
                    item[field] = val
        parsed.append(item)

    return parsed


class VehicleUpdateService:
    """Executes sequential, verified Part-B vehicle updates on Veh_upd.aspx."""

    async def _fetch_portal_ewb_info(self, page: Page, ewb_no: str) -> Dict[str, Any]:
        """Verify EWB identity and current vehicle via EBPrint.aspx?cal=1."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.dismiss()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(EBPRINT_URL, wait_until="domcontentloaded", timeout=25000)
            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please log in again.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            input_box = page.locator("#ctl00_ContentPlaceHolder1_txt_ebillno")
            await input_box.wait_for(state="visible", timeout=15000)
            await input_box.fill(ewb_no)
            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                    await page.locator("#ctl00_ContentPlaceHolder1_btn_go").click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please log in again.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            html = await page.content()
            parsed = parse_ebprint_html(html, ewb_no)
            if not parsed["found"] and dialog_messages:
                parsed["error"] = dialog_messages[-1].strip()
            return parsed
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def _submit_veh_upd_form(
        self,
        page: Page,
        ewb_no: str,
        new_vehicle: str,
        place_of_change: str,
        reason_code: str,
        trans_doc_no: str,
        trans_doc_date: str,
    ) -> Tuple[bool, str]:
        """Fill and submit Veh_upd.aspx for a single E-Way Bill."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.accept()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(VEH_UPD_URL, wait_until="domcontentloaded", timeout=25000)
            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please log in again.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            ewb_input = page.locator(
                "#ctl00_ContentPlaceHolder1_txt_ebillno, #ctl00_ContentPlaceHolder1_txtEwbNo, input[id*='txt_ebillno'], input[id*='txtEwb']"
            ).first
            await ewb_input.wait_for(state="visible", timeout=15000)
            await ewb_input.fill(ewb_no)

            go_btn = page.locator(
                "#ctl00_ContentPlaceHolder1_btn_go, #ctl00_ContentPlaceHolder1_btnGo, input[id*='btn_go'], input[id*='btnGo']"
            ).first
            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                    await go_btn.click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please log in again.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            if dialog_messages:
                return False, dialog_messages[-1].strip()

            veh_input = page.locator(
                "#ctl00_ContentPlaceHolder1_txt_vehno, #ctl00_ContentPlaceHolder1_txtVehNo, input[id*='txtVeh'], input[id*='txt_veh']"
            ).first
            await veh_input.wait_for(state="visible", timeout=15000)
            await veh_input.fill(new_vehicle)

            place_input = page.locator(
                "#ctl00_ContentPlaceHolder1_txt_place, #ctl00_ContentPlaceHolder1_txtPlace, input[id*='txtPlace'], input[id*='txt_place']"
            ).first
            await place_input.fill(place_of_change)

            reason_ddl = page.locator(
                "#ctl00_ContentPlaceHolder1_ddl_reason, #ctl00_ContentPlaceHolder1_ddlReason, select[id*='Reason'], select[id*='reason']"
            ).first
            await reason_ddl.select_option(reason_code)

            if trans_doc_no:
                doc_no_input = page.locator(
                    "#ctl00_ContentPlaceHolder1_txt_transdocno, input[id*='TransDocNo'], input[id*='transdocno']"
                ).first
                if await doc_no_input.count() > 0:
                    await doc_no_input.fill(trans_doc_no)

            if trans_doc_date:
                doc_dt_input = page.locator(
                    "#ctl00_ContentPlaceHolder1_txt_transdocdt, input[id*='TransDocDt'], input[id*='transdocdt']"
                ).first
                if await doc_dt_input.count() > 0:
                    await doc_dt_input.fill(trans_doc_date)

            submit_btn = page.locator(
                "#ctl00_ContentPlaceHolder1_btn_submit, #ctl00_ContentPlaceHolder1_btnSubmit, input[id*='btnSubmit'], input[id*='btn_submit']"
            ).first
            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                    await submit_btn.click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            if dialog_messages:
                msg = dialog_messages[-1].strip()
                is_ok = "success" in msg.lower() or "updated" in msg.lower()
                return is_ok, msg

            for err_sel in ("#ctl00_ContentPlaceHolder1_lbl_error", "#lbl_error", ".alert-danger"):
                loc = page.locator(err_sel).first
                if await loc.count() > 0 and await loc.is_visible():
                    txt = (await loc.inner_text()).strip()
                    if txt:
                        return False, txt

            for ok_sel in ("#ctl00_ContentPlaceHolder1_lbl_msg", "#lbl_msg", ".alert-success"):
                loc = page.locator(ok_sel).first
                if await loc.count() > 0 and await loc.is_visible():
                    txt = (await loc.inner_text()).strip()
                    if txt:
                        return True, txt

            return True, "Submitted to portal; awaiting history verification."
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def execute_bulk_update(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
        validated_rows: List[Dict[str, Any]],
    ) -> Tuple[str, List[EwayVehicleUpdate]]:
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        bulk_op_id = f"veh_{secrets.token_hex(8)}"

        models: List[EwayVehicleUpdate] = []
        for row in validated_rows:
            m = EwayVehicleUpdate(
                bulk_operation_id=bulk_op_id,
                gst_account_id=account.id,
                row_index=row["row_index"],
                ewb_number=row["ewb_number"],
                transport_mode=row["transport_mode"],
                new_vehicle=row["vehicle_number"],
                place_of_change=row["place_of_change"],
                reason_code=row["reason_code"],
                reason_label=row["reason_label"],
                trans_doc_no=row["trans_doc_no"] or None,
                trans_doc_date=row["trans_doc_date"] or None,
                execution_status="pending",
            )
            db.add(m)
            models.append(m)

        await db.commit()
        for m in models:
            await db.refresh(m)

        total = len(models)
        for idx, record in enumerate(models, start=1):
            record.execution_status = "verifying"
            await db.commit()
            await ws_manager.broadcast(
                "vehicle-update",
                {
                    "event": "row_started",
                    "bulk_operation_id": bulk_op_id,
                    "row_index": record.row_index,
                    "ewb_number": record.ewb_number,
                    "completed": idx - 1,
                    "total": total,
                },
            )

            try:
                # Step 1: Verify EWB identity and current vehicle
                pre_info = await self._fetch_portal_ewb_info(session.page, record.ewb_number)
                if not pre_info.get("found"):
                    record.execution_status = "failed"
                    record.portal_response = pre_info.get("error") or "E-Way Bill not found on portal."
                    await db.commit()
                    await ws_manager.broadcast(
                        "vehicle-update",
                        {
                            "event": "row_finished",
                            "bulk_operation_id": bulk_op_id,
                            "row_index": record.row_index,
                            "ewb_number": record.ewb_number,
                            "execution_status": record.execution_status,
                            "portal_response": record.portal_response,
                            "completed": idx,
                            "total": total,
                        },
                    )
                    continue

                record.previous_vehicle = pre_info.get("latest_vehicle") or None

                # Step 2: Submit individual row update on Veh_upd.aspx
                submitted_ok, portal_msg = await self._submit_veh_upd_form(
                    page=session.page,
                    ewb_no=record.ewb_number,
                    new_vehicle=record.new_vehicle,
                    place_of_change=record.place_of_change,
                    reason_code=record.reason_code,
                    trans_doc_no=record.trans_doc_no or "",
                    trans_doc_date=record.trans_doc_date or "",
                )

                # Step 3: Verify updated vehicle history (never blindly retry)
                post_info = await self._fetch_portal_ewb_info(session.page, record.ewb_number)
                latest_veh = re.sub(r"[\s-]+", "", (post_info.get("latest_vehicle") or "")).upper()

                if latest_veh == record.new_vehicle:
                    record.execution_status = "verified_success"
                    record.portal_response = portal_msg
                    record.verified_at = datetime.now(timezone.utc)

                    # Update MySQL master only after verification
                    master_res = await db.execute(
                        select(EwayBill).where(
                            EwayBill.gst_account_id == account.id,
                            EwayBill.ewb_number == record.ewb_number,
                        )
                    )
                    master_bill = master_res.scalar_one_or_none()
                    if master_bill is not None:
                        master_bill.last_synced_at = datetime.now(timezone.utc)
                else:
                    record.execution_status = "failed"
                    record.portal_response = (
                        portal_msg
                        if not submitted_ok
                        else f"Submission response '{portal_msg}', but latest vehicle on portal is '{latest_veh or 'UNKNOWN'}'."
                    )
                await db.commit()
            except AppException as exc:
                if exc.code == "SESSION_EXPIRED":
                    await session_manager.close_session(session.session_id)
                    record.execution_status = "failed"
                    record.portal_response = exc.message
                    for rem in models[idx:]:
                        rem.execution_status = "skipped"
                        rem.portal_response = "Skipped due to portal session expiry."
                    await db.commit()
                    await ws_manager.broadcast(
                        "vehicle-update",
                        {"event": "session_expired", "bulk_operation_id": bulk_op_id, "message": exc.message},
                    )
                    raise
                record.execution_status = "failed"
                record.portal_response = exc.message
                await db.commit()
            except Exception as exc:
                logger.warning("Vehicle update error for EWB %s: %s", record.ewb_number, exc)
                record.execution_status = "failed"
                record.portal_response = str(exc)
                await db.commit()

            await ws_manager.broadcast(
                "vehicle-update",
                {
                    "event": "row_finished",
                    "bulk_operation_id": bulk_op_id,
                    "row_index": record.row_index,
                    "ewb_number": record.ewb_number,
                    "execution_status": record.execution_status,
                    "portal_response": record.portal_response,
                    "completed": idx,
                    "total": total,
                },
            )
            await asyncio.sleep(0.8)

        await ws_manager.broadcast(
            "vehicle-update",
            {"event": "completed", "bulk_operation_id": bulk_op_id},
        )
        return bulk_op_id, models


vehicle_update_service = VehicleUpdateService()
