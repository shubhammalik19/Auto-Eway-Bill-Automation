"""Single & Bulk Consolidated E-Way Bill Generation on TripSheetGeneration.aspx."""

import asyncio
import csv
from datetime import datetime, timezone
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from bs4 import BeautifulSoup
from fastapi import status
import openpyxl
from playwright.async_api import Dialog, Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import AppException
from models.consolidated_eway_bill import (
    CewbGenerationGroup,
    CewbGenerationJob,
    ConsolidatedEwayBill,
    ConsolidatedEwayBillDetail,
)
from routers.ws import ws_manager
from services.ewaybill.expiring_sync import get_or_create_gst_account
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

TRIP_SHEET_URL = "https://ewaybillgst.gov.in/TripSheet/TripSheetGeneration.aspx"

BULK_CEWB_TEMPLATE_HEADERS = [
    "Group ID",
    "Transport Mode",
    "From State",
    "From Place",
    "Vehicle Number",
    "EWB Number",
]


def _clean_text(val: Any) -> str:
    return re.sub(r"\s+", " ", str(val or "")).strip()


def generate_cewb_template_bytes(fmt: str) -> bytes:
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "BulkCEWB"
        ws.append(BULK_CEWB_TEMPLATE_HEADERS)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    buf_s = io.StringIO()
    csv.writer(buf_s).writerow(BULK_CEWB_TEMPLATE_HEADERS)
    return buf_s.getvalue().encode("utf-8-sig")


def parse_cewb_import_file(filename: str, raw_bytes: bytes) -> List[Dict[str, str]]:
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
        "group id": "group_id",
        "group": "group_id",
        "transport mode": "transport_mode",
        "mode": "transport_mode",
        "from state": "from_state",
        "state": "from_state",
        "from place": "from_place",
        "place": "from_place",
        "vehicle number": "vehicle_number",
        "vehicle no": "vehicle_number",
        "ewb number": "ewb_number",
        "ewb no": "ewb_number",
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
            0: "group_id",
            1: "transport_mode",
            2: "from_state",
            3: "from_place",
            4: "vehicle_number",
            5: "ewb_number",
        }

    parsed: List[Dict[str, str]] = []
    for raw_row in rows[start_row:]:
        if not any(_clean_text(c) for c in raw_row):
            continue
        item = {
            "group_id": "",
            "transport_mode": "Road",
            "from_state": "",
            "from_place": "",
            "vehicle_number": "",
            "ewb_number": "",
        }
        for idx, field in col_idx.items():
            if idx < len(raw_row) and raw_row[idx] is not None:
                val = _clean_text(raw_row[idx])
                if field == "transport_mode" and not val:
                    item[field] = "Road"
                else:
                    item[field] = val
        parsed.append(item)
    return parsed


def group_and_validate_rows(rows: List[Dict[str, Any]]) -> Tuple[bool, List[Dict[str, Any]], List[str]]:
    """
    Group rows strictly by Group ID (never auto-merging by vehicle number).
    Validate 12-digit EWBs, consistent group transport details, within-group duplicates (error),
    and cross-group duplicates (warning).
    """
    groups_map: Dict[str, Dict[str, Any]] = {}
    global_ewb_groups: Dict[str, List[str]] = {}
    global_warnings: List[str] = []
    all_valid = True

    for idx, row in enumerate(rows, start=1):
        gid = _clean_text(row.get("group_id")) or "G1"
        mode = _clean_text(row.get("transport_mode") or "Road") or "Road"
        from_state = _clean_text(row.get("from_state"))
        from_place = _clean_text(row.get("from_place"))
        veh = re.sub(r"[\s-]+", "", _clean_text(row.get("vehicle_number"))).upper()
        ewb = re.sub(r"\D", "", _clean_text(row.get("ewb_number")))

        if gid not in groups_map:
            groups_map[gid] = {
                "group_id": gid,
                "transport_mode": mode,
                "from_state": from_state,
                "from_place": from_place,
                "vehicle_number": veh,
                "ewb_numbers": [],
                "errors": [],
                "warnings": [],
                "seen_ewbs": set(),
            }

        grp = groups_map[gid]
        if (
            grp["transport_mode"] != mode
            or grp["from_state"] != from_state
            or grp["from_place"].lower() != from_place.lower()
            or grp["vehicle_number"] != veh
        ):
            grp["errors"].append(
                f"Row {idx}: Inconsistent transport details inside Group '{gid}'."
            )

        if not re.fullmatch(r"\d{12}", ewb):
            grp["errors"].append(f"Row {idx}: EWB '{row.get('ewb_number')}' must be 12 digits.")
        elif ewb in grp["seen_ewbs"]:
            grp["errors"].append(f"Row {idx}: Duplicate EWB '{ewb}' within Group '{gid}'.")
        else:
            grp["seen_ewbs"].add(ewb)
            grp["ewb_numbers"].append(ewb)
            global_ewb_groups.setdefault(ewb, []).append(gid)

    for ewb, gids in global_ewb_groups.items():
        if len(gids) > 1:
            msg = f"EWB {ewb} appears in multiple groups: {', '.join(gids)}."
            global_warnings.append(msg)
            for gid in gids:
                groups_map[gid]["warnings"].append(msg)

    output_groups: List[Dict[str, Any]] = []
    for gid, grp in groups_map.items():
        if grp["transport_mode"] != "Road":
            grp["errors"].append("Only Road transport mode is supported initially.")
        if not grp["from_state"]:
            grp["errors"].append("From State is required.")
        if not grp["from_place"]:
            grp["errors"].append("From Place is required.")
        if not re.fullmatch(r"[A-Z0-9]{4,15}", grp["vehicle_number"]):
            grp["errors"].append("Valid Vehicle Number is required.")
        if not grp["ewb_numbers"]:
            grp["errors"].append("At least one valid E-Way Bill is required.")

        is_valid = len(grp["errors"]) == 0
        if not is_valid:
            all_valid = False

        output_groups.append(
            {
                "group_id": gid,
                "transport_mode": grp["transport_mode"],
                "from_state": grp["from_state"],
                "from_place": grp["from_place"],
                "vehicle_number": grp["vehicle_number"],
                "ewb_numbers": grp["ewb_numbers"],
                "valid": is_valid,
                "errors": grp["errors"],
                "warnings": grp["warnings"],
            }
        )

    return all_valid, output_groups, global_warnings


class CewbGenerationService:
    """Automates TripSheetGeneration.aspx for Single and Bulk Consolidated EWB generation."""

    async def _check_portal_gate(self, page: Page) -> None:
        landed = page.url.lower()
        if "login.aspx" in landed:
            raise AppException(
                message="Portal session expired. Please re-authenticate.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="SESSION_EXPIRED",
            )
        if "mandatory2fa" in landed:
            raise AppException(
                message="Portal requires Mandatory 2FA verification.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="VERIFICATION_REQUIRED",
            )
        if "change_password" in landed:
            raise AppException(
                message="Portal requires updating your expired password on ewaybillgst.gov.in.",
                status_code=status.HTTP_403_FORBIDDEN,
                code="PORTAL_PASSWORD_CHANGE_REQUIRED",
            )

    async def fetch_states(self, session: AuthenticatedSession) -> List[Dict[str, str]]:
        """Dynamically retrieve state options from #slFromState on TripSheetGeneration.aspx."""
        page = session.page
        await page.goto(TRIP_SHEET_URL, wait_until="domcontentloaded", timeout=30000)
        await self._check_portal_gate(page)

        ddl = page.locator("#slFromState")
        await ddl.wait_for(state="visible", timeout=15000)
        return await ddl.evaluate(
            """el => Array.from(el.options).map(o => ({
                value: (o.value || '').trim(),
                name: (o.textContent || '').trim()
            })).filter(o => o.value && o.value !== '0')"""
        )

    async def _populate_and_lookup_group(
        self,
        page: Page,
        group: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Open TripSheetGeneration.aspx, fill vehicle details, enter EWBs + Tab, and extract portal data."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.accept()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(TRIP_SHEET_URL, wait_until="domcontentloaded", timeout=30000)
            await self._check_portal_gate(page)

            # 1. Select Road transport mode
            road_radio = page.locator("#ctl00_ContentPlaceHolder1_rblTransMode_0")
            await road_radio.wait_for(state="visible", timeout=15000)
            if not await road_radio.is_checked():
                await road_radio.click()

            # 2. Select From State (by value or label)
            state_ddl = page.locator("#slFromState")
            await state_ddl.wait_for(state="visible", timeout=15000)
            try:
                await state_ddl.select_option(value=group["from_state"])
            except Exception:
                await state_ddl.select_option(label=group["from_state"])

            # 3. Fill From Place and Vehicle Number
            await page.locator("#txt_fromplc").fill(group["from_place"])
            veh_input = page.locator("#txt_vhicl")
            await veh_input.fill(group["vehicle_number"])
            await veh_input.press("Tab")
            await page.wait_for_timeout(400)

            vehicle_warning = dialog_messages.pop() if dialog_messages else None

            # 4. Enter each EWB number into .cls_ewbno and press Tab to trigger GetEwayBillData
            ewb_details: List[Dict[str, Any]] = []
            for idx, ewb_no in enumerate(group["ewb_numbers"]):
                ewb_inputs = page.locator("#Tbl_ewaybills .cls_ewbno")
                count = await ewb_inputs.count()
                if idx >= count:
                    add_btn = page.locator(".add_ewaybill").first
                    if await add_btn.count() > 0:
                        await add_btn.click()
                        await page.wait_for_timeout(200)

                target_input = page.locator("#Tbl_ewaybills .cls_ewbno").nth(idx)
                await target_input.wait_for(state="visible", timeout=10000)
                await target_input.fill(ewb_no)
                await target_input.press("Tab")
                await page.wait_for_timeout(800)

                row_alert = dialog_messages.pop() if dialog_messages else None
                row_data = await page.evaluate(
                    """(rowIdx) => {
                        const rows = document.querySelectorAll('#Tbl_ewaybills tbody tr');
                        const tr = rows[rowIdx];
                        if (!tr) return null;
                        const cells = Array.from(tr.querySelectorAll('td')).map(td => (td.innerText || '').trim());
                        return cells;
                    }""",
                    idx,
                )

                if row_alert:
                    ewb_details.append(
                        {
                            "ewb_number": ewb_no,
                            "valid": False,
                            "validation_status": row_alert,
                        }
                    )
                elif row_data and len(row_data) >= 7:
                    ewb_details.append(
                        {
                            "ewb_number": ewb_no,
                            "ewb_date": row_data[1] if len(row_data) > 1 else "",
                            "generated_by": row_data[2] if len(row_data) > 2 else "",
                            "invoice_number": row_data[3] if len(row_data) > 3 else "",
                            "invoice_date": row_data[4] if len(row_data) > 4 else "",
                            "invoice_amount": row_data[5] if len(row_data) > 5 else "",
                            "source_place": row_data[6] if len(row_data) > 6 else "",
                            "valid_until": row_data[7] if len(row_data) > 7 else "",
                            "valid": True,
                            "validation_status": "Valid",
                        }
                    )
                else:
                    ewb_details.append(
                        {
                            "ewb_number": ewb_no,
                            "valid": False,
                            "validation_status": "Portal did not return EWB details.",
                        }
                    )

            return {
                "group_id": group["group_id"],
                "vehicle_warning": vehicle_warning,
                "ewb_details": ewb_details,
                "all_ewbs_valid": all(d["valid"] for d in ewb_details),
            }
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def preview_groups(
        self,
        session: AuthenticatedSession,
        groups: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for grp in groups:
            if not grp["valid"]:
                results.append(
                    {
                        "group_id": grp["group_id"],
                        "vehicle_warning": None,
                        "ewb_details": [],
                        "all_ewbs_valid": False,
                    }
                )
                continue
            info = await self._populate_and_lookup_group(session.page, grp)
            results.append(info)
        return results

    async def _submit_active_tripsheet(self, page: Page) -> Tuple[str, Optional[str], str]:
        """Click #btnsbmt on TripSheetGeneration.aspx and capture CEWB number or uncertain state."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.accept()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            submit_btn = page.locator("#btnsbmt")
            await submit_btn.wait_for(state="visible", timeout=10000)
            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=25000):
                    await submit_btn.click()
            except Exception:
                await page.wait_for_timeout(2000)

            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired during submission.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            body_text = await page.locator("body").inner_text()
            combined = " ".join(dialog_messages) + " " + body_text
            match = re.search(r"(\d{10,14})", combined)

            if dialog_messages and any(w in dialog_messages[-1].lower() for w in ("error", "invalid", "fail")):
                return "failed", None, dialog_messages[-1].strip()

            if match and ("consolidated" in combined.lower() or "cewb" in combined.lower() or "success" in combined.lower()):
                return "verified_success", match.group(1), dialog_messages[-1] if dialog_messages else "Consolidated E-Way Bill generated."

            # Uncertain result: never blindly retry!
            return "uncertain", None, (dialog_messages[-1] if dialog_messages else "Uncertain response from portal; reconcile before resubmitting.")
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def execute_generation(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
        groups: List[Dict[str, Any]],
        mode: str,
        confirm_vehicle_warning: bool = False,
    ) -> Tuple[CewbGenerationJob, List[CewbGenerationGroup]]:
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        job = CewbGenerationJob(
            gst_account_id=account.id,
            mode=mode,
            status="running",
            total_groups=len(groups),
            started_at=datetime.now(timezone.utc),
        )
        db.add(job)
        await db.flush()

        group_models: List[CewbGenerationGroup] = []
        for grp in groups:
            gm = CewbGenerationGroup(
                job_id=job.id,
                gst_account_id=account.id,
                group_id=grp["group_id"],
                transport_mode=grp["transport_mode"],
                from_state_code=grp["from_state"],
                from_state_name=grp.get("from_state_name") or grp["from_state"],
                from_place=grp["from_place"],
                vehicle_number=grp["vehicle_number"],
                ewb_numbers_json=json.dumps(grp["ewb_numbers"]),
                execution_status="pending",
                confirmed_vehicle_warning=confirm_vehicle_warning,
            )
            db.add(gm)
            group_models.append(gm)

        await db.commit()
        await db.refresh(job)
        for gm in group_models:
            await db.refresh(gm)

        total = len(group_models)
        for idx, gm in enumerate(group_models, start=1):
            grp_dict = groups[idx - 1]
            await ws_manager.broadcast(
                "cewb-generation",
                {
                    "event": "group_started",
                    "job_id": job.id,
                    "group_id": gm.group_id,
                    "completed": idx - 1,
                    "total": total,
                },
            )

            try:
                preview_info = await self._populate_and_lookup_group(session.page, grp_dict)
                if preview_info.get("vehicle_warning") and not confirm_vehicle_warning:
                    gm.vehicle_warning = preview_info["vehicle_warning"]
                    gm.execution_status = "failed"
                    gm.portal_response = f"Vehicle warning requires confirmation: {preview_info['vehicle_warning']}"
                    job.failed_groups += 1
                    await db.commit()
                    continue

                if not preview_info["all_ewbs_valid"]:
                    invalid_msgs = [
                        f"{d['ewb_number']}: {d['validation_status']}"
                        for d in preview_info["ewb_details"]
                        if not d["valid"]
                    ]
                    gm.execution_status = "failed"
                    gm.portal_response = "; ".join(invalid_msgs) or "One or more EWBs failed portal validation."
                    job.failed_groups += 1
                    await db.commit()
                    continue

                exec_status, cewb_no, portal_msg = await self._submit_active_tripsheet(session.page)
                gm.execution_status = exec_status
                gm.generated_cewb_number = cewb_no
                gm.portal_response = portal_msg

                if exec_status == "verified_success" and cewb_no:
                    now = datetime.now(timezone.utc)
                    gm.verified_at = now
                    job.succeeded_groups += 1

                    # Upsert into consolidated_eway_bills without creating duplicate master records
                    existing_cewb = await db.scalar(
                        select(ConsolidatedEwayBill).where(
                            ConsolidatedEwayBill.gst_account_id == account.id,
                            ConsolidatedEwayBill.cewb_number == cewb_no,
                        )
                    )
                    if existing_cewb is None:
                        existing_cewb = ConsolidatedEwayBill(
                            gst_account_id=account.id,
                            cewb_number=cewb_no,
                            cewb_date=now,
                            from_place=gm.from_place,
                            from_state=gm.from_state_name,
                            transport_mode=gm.transport_mode,
                            vehicle_number=gm.vehicle_number,
                            status="Generated",
                            first_synced_at=now,
                            last_synced_at=now,
                        )
                        db.add(existing_cewb)
                        await db.flush()

                    # Save consolidated_eway_bill_details relationships
                    for d in preview_info["ewb_details"]:
                        existing_det = await db.scalar(
                            select(ConsolidatedEwayBillDetail).where(
                                ConsolidatedEwayBillDetail.gst_account_id == account.id,
                                ConsolidatedEwayBillDetail.cewb_number == cewb_no,
                                ConsolidatedEwayBillDetail.ewb_number == d["ewb_number"],
                            )
                        )
                        if existing_det is None:
                            db.add(
                                ConsolidatedEwayBillDetail(
                                    gst_account_id=account.id,
                                    consolidated_eway_bill_id=existing_cewb.id,
                                    cewb_number=cewb_no,
                                    ewb_number=d["ewb_number"],
                                    ewb_date_raw=d.get("ewb_date"),
                                    generated_by=d.get("generated_by"),
                                    invoice_number=d.get("invoice_number"),
                                    invoice_date_raw=d.get("invoice_date"),
                                    invoice_amount=d.get("invoice_amount"),
                                    source_place=d.get("source_place"),
                                    valid_until_raw=d.get("valid_until"),
                                )
                            )
                else:
                    job.failed_groups += 1

                await db.commit()
            except AppException as exc:
                if exc.code == "SESSION_EXPIRED":
                    await session_manager.close_session(session.session_id)
                    gm.execution_status = "failed"
                    gm.portal_response = exc.message
                    for rem in group_models[idx:]:
                        rem.execution_status = "skipped"
                        rem.portal_response = "Skipped due to portal session expiry."
                    job.status = "paused_session_expired"
                    await db.commit()
                    await ws_manager.broadcast(
                        "cewb-generation",
                        {"event": "session_expired", "job_id": job.id, "message": exc.message},
                    )
                    raise
                gm.execution_status = "failed"
                gm.portal_response = exc.message
                job.failed_groups += 1
                await db.commit()
            except Exception as exc:
                logger.warning("CEWB generation error for group %s: %s", gm.group_id, exc)
                gm.execution_status = "failed"
                gm.portal_response = str(exc)
                job.failed_groups += 1
                await db.commit()

            await ws_manager.broadcast(
                "cewb-generation",
                {
                    "event": "group_finished",
                    "job_id": job.id,
                    "group_id": gm.group_id,
                    "execution_status": gm.execution_status,
                    "generated_cewb_number": gm.generated_cewb_number,
                    "portal_response": gm.portal_response,
                    "completed": idx,
                    "total": total,
                },
            )
            await asyncio.sleep(0.8)

        job.status = "partial" if job.failed_groups > 0 else "completed"
        job.completed_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(job)
        return job, group_models


cewb_generation_service = CewbGenerationService()

