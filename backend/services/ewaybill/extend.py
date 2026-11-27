"""Bulk E-Way Bill Extension service (prepare, validate, execute, and verify)."""

import asyncio
from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import status
from playwright.async_api import Dialog, Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import AppException
from models.eway_bill import EwayBill
from models.extension import EwayBillExtension, EwayExtensionJob
from routers.ws import ws_manager
from services.ewaybill.expiring_sync import (
    extract_pincode,
    get_or_create_gst_account,
    parse_indian_datetime,
)
from services.ewaybill.fetch import EBPRINT_URL, parse_ebprint_html
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

EXTENSION_URL = "https://ewaybillgst.gov.in/BillGeneration/EwbExtension.aspx"

EXTENSION_REASON_MAP: Dict[str, str] = {
    "1": "Natural Calamity",
    "2": "Law & Order",
    "4": "Transhipment",
    "5": "Accident",
    "99": "Others",
}


def _extract_distance_km(valid_from_text: str) -> str:
    match = re.search(r"\[(\d+)\s*Kms?\]", valid_from_text or "", re.IGNORECASE)
    return match.group(1) if match else ""


def _extract_place_and_state(place_of_dispatch: str) -> Tuple[str, str]:
    """Extract consignor place and state from EBPrint place_of_dispatch text."""
    raw = re.sub(r"\s*[-,]?\s*\b[1-9]\d{5}\b\s*$", "", (place_of_dispatch or "").strip()).strip(" ,-")
    if not raw:
        return "", ""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) >= 2:
        return ", ".join(parts[:-1]), parts[-1]
    return parts[0], ""


def validate_extension_rows(rows: List[Dict[str, Any]]) -> Tuple[bool, Dict[str, Any]]:
    """Validate extension rows independently and detect duplicates & vehicle groupings."""
    seen_ewbs: Dict[str, int] = {}
    validated: List[Dict[str, Any]] = []
    vehicle_groups: Dict[str, List[str]] = {}
    eligible_count = 0
    ineligible_count = 0
    missing_fields: Set[str] = set()

    for idx, row in enumerate(rows, start=1):
        ewb = re.sub(r"\D", "", str(row.get("ewb_number") or ""))
        veh = re.sub(r"[\s-]+", "", str(row.get("vehicle_number") or "")).upper()
        place = str(row.get("current_place") or "").strip()
        pincode = re.sub(r"\D", "", str(row.get("current_pincode") or ""))
        state = str(row.get("current_state") or "").strip()
        dest_pin = re.sub(r"\D", "", str(row.get("destination_pincode") or ""))
        reason_code = str(row.get("reason_code") or "").strip()
        remarks = str(row.get("remarks") or "").strip()
        mode = str(row.get("transport_mode") or "Road").strip() or "Road"
        consignment_status = str(row.get("consignment_status") or "In Transit").strip()
        transit_type = str(row.get("transit_type") or "Road").strip()
        vehicle_type = str(row.get("vehicle_type") or "Regular").strip()
        doc_no = str(row.get("trans_doc_no") or "").strip()
        doc_date = str(row.get("trans_doc_date") or "").strip()

        rem_dist_raw = row.get("remaining_distance")
        try:
            rem_dist = int(str(rem_dist_raw).strip()) if rem_dist_raw not in (None, "") else 0
        except ValueError:
            rem_dist = 0

        errors: Dict[str, str] = {}
        if not re.fullmatch(r"\d{12}", ewb):
            errors["ewb_number"] = "EWB Number must be 12 digits."
        elif ewb in seen_ewbs:
            errors["ewb_number"] = f"Duplicate EWB (same as row {seen_ewbs[ewb]})."
        else:
            seen_ewbs[ewb] = idx

        if mode == "Road" and not re.fullmatch(r"[A-Z0-9]{4,15}", veh):
            errors["vehicle_number"] = "Vehicle Number required."
            missing_fields.add("Vehicle Number")

        if not place:
            errors["current_place"] = "Current Place required."
            missing_fields.add("Current Place")

        if not re.fullmatch(r"[1-9]\d{5}", pincode):
            errors["current_pincode"] = "6-digit Current Pincode required."
            missing_fields.add("Current Pincode")

        if not state:
            errors["current_state"] = "Current State required."
            missing_fields.add("Current State")

        if rem_dist <= 0 or rem_dist > 9999:
            errors["remaining_distance"] = "Remaining Distance (1-9999 km) required."
            missing_fields.add("Remaining Distance")

        if reason_code not in EXTENSION_REASON_MAP:
            errors["reason_code"] = "Extension Reason required."
            missing_fields.add("Extension Reason")

        if not remarks:
            errors["remarks"] = "Remarks required."
            missing_fields.add("Remarks")

        is_eligible = len(errors) == 0
        if is_eligible:
            eligible_count += 1
        else:
            ineligible_count += 1

        if veh:
            vehicle_groups.setdefault(veh, []).append(ewb or f"Row {idx}")

        validated.append(
            {
                "row_index": idx,
                "ewb_number": ewb,
                "existing_validity": str(row.get("existing_validity") or ""),
                "vehicle_number": veh,
                "current_place": place,
                "current_pincode": pincode,
                "current_state": state,
                "destination_pincode": dest_pin,
                "original_distance": str(row.get("original_distance") or ""),
                "remaining_distance": rem_dist if rem_dist > 0 else None,
                "reason_code": reason_code,
                "reason_label": EXTENSION_REASON_MAP.get(reason_code, ""),
                "remarks": remarks,
                "consignment_status": consignment_status,
                "transit_type": transit_type,
                "transport_mode": mode,
                "vehicle_type": vehicle_type,
                "trans_doc_no": doc_no,
                "trans_doc_date": doc_date,
                "eligible": is_eligible,
                "errors": errors,
                "validation_status": "Eligible" if is_eligible else "; ".join(errors.values()),
            }
        )

    summary = {
        "all_valid": ineligible_count == 0,
        "total": len(validated),
        "eligible_count": eligible_count,
        "ineligible_count": ineligible_count,
        "missing_fields": sorted(missing_fields),
        "vehicle_groups": vehicle_groups,
        "rows": validated,
    }
    return ineligible_count == 0, summary


class ExtendService:
    """Prepares, validates, and executes Bulk E-Way Bill extensions on EwbExtension.aspx."""

    def __init__(self) -> None:
        self._cancelled_jobs: Set[int] = set()

    def request_cancel(self, job_id: int) -> None:
        self._cancelled_jobs.add(job_id)

    async def _fetch_print_details(self, page: Page, ewb_no: str) -> Dict[str, Any]:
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

    async def prepare_rows(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
        ewb_numbers: List[str],
    ) -> List[Dict[str, Any]]:
        """Fetch latest Print details for selected EWBs and sync verified master fields."""
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        prepared: List[Dict[str, Any]] = []

        for ewb_no in ewb_numbers:
            digits = re.sub(r"\D", "", ewb_no)
            if not re.fullmatch(r"\d{12}", digits):
                continue

            parsed = await self._fetch_print_details(session.page, digits)
            if not parsed.get("found"):
                prepared.append(
                    {
                        "ewb_number": digits,
                        "found": False,
                        "validation_status": parsed.get("error") or "Not found on portal",
                    }
                )
                continue

            dest_pin = extract_pincode(parsed.get("place_of_delivery")) or ""
            src_pin = extract_pincode(parsed.get("place_of_dispatch")) or ""
            src_place, src_state = _extract_place_and_state(parsed.get("place_of_dispatch") or "")
            orig_dist = _extract_distance_km(parsed.get("valid_from", ""))
            veh_hist = parsed.get("vehicle_history") or []
            if not src_place and veh_hist:
                src_place = (veh_hist[0].get("from_place") or "").strip()
            latest_mode = veh_hist[0].get("mode", "Road") if veh_hist else "Road"
            cewb_no = veh_hist[0].get("cewb_no", "") if veh_hist else ""

            # Update master without overwriting existing valid information with missing values
            master = await db.scalar(
                select(EwayBill).where(
                    EwayBill.gst_account_id == account.id,
                    EwayBill.ewb_number == digits,
                )
            )
            now = datetime.now(timezone.utc)
            if master is not None:
                if parsed.get("valid_until"):
                    dt = parse_indian_datetime(parsed["valid_until"])
                    if dt is not None:
                        master.valid_until = dt
                if dest_pin:
                    master.to_pincode = dest_pin
                if src_pin:
                    master.from_pincode = src_pin
                if parsed.get("supplier_gstin"):
                    master.from_gstin_info = parsed["supplier_gstin"]
                if parsed.get("recipient_gstin"):
                    master.to_gstin_info = parsed["recipient_gstin"]
                if parsed.get("document_no"):
                    master.doc_number = parsed["document_no"]
                master.last_synced_at = now
                await db.commit()

            prepared.append(
                {
                    "ewb_number": digits,
                    "found": True,
                    "existing_validity": parsed.get("valid_until", ""),
                    "vehicle_number": parsed.get("latest_vehicle", ""),
                    "current_place": src_place,
                    "current_pincode": src_pin,
                    "current_state": src_state,
                    "destination_pincode": dest_pin,
                    "source_pincode": src_pin,
                    "source_place": src_place,
                    "source_state": src_state,
                    "original_distance": orig_dist,
                    "remaining_distance": None,
                    "reason_code": "",
                    "remarks": "",
                    "consignment_status": "In Transit",
                    "transit_type": "Road",
                    "transport_mode": latest_mode or "Road",
                    "vehicle_type": "Regular",
                    "trans_doc_no": parsed.get("document_no", ""),
                    "trans_doc_date": parsed.get("document_date", ""),
                    "consignor": parsed.get("supplier_gstin", ""),
                    "consignee": parsed.get("recipient_gstin", ""),
                    "cewb_number": cewb_no,
                    "validation_status": "Needs location, distance & reason",
                }
            )

        return prepared

    async def _submit_single_extension(
        self,
        page: Page,
        row: Dict[str, Any],
    ) -> Tuple[str, str]:
        """Execute extension for one row on EwbExtension.aspx."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.accept()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(EXTENSION_URL, wait_until="domcontentloaded", timeout=25000)
            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please re-authenticate.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            ewb_input = page.locator("#ctl00_ContentPlaceHolder1_txt_no")
            await ewb_input.wait_for(state="visible", timeout=15000)
            await ewb_input.fill(row["ewb_number"])

            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                    await page.locator("#ctl00_ContentPlaceHolder1_Btn_go").click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please re-authenticate.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            if dialog_messages:
                return "failed", dialog_messages[-1].strip()

            yes_radio = page.locator("#rbn_extent_0")
            if await yes_radio.count() == 0:
                return "failed", "Extension option (#rbn_extent_0) not available; EWB may be ineligible."

            await yes_radio.scroll_into_view_if_needed()
            await yes_radio.click()
            await page.wait_for_timeout(400)

            await page.locator("#ddl_extend").select_option(row["reason_code"])
            await page.locator("#txtRemarks").fill(row["remarks"])

            if await page.locator("#slFromState").count() > 0:
                try:
                    await page.locator("#slFromState").select_option(label=row["current_state"])
                except Exception:
                    try:
                        await page.locator("#slFromState").select_option(value=row["current_state"])
                    except Exception:
                        pass

            await page.locator("#txt_vehFromPlace").fill(row["current_place"])
            await page.locator("#txtFromEnteredPinCode").fill(row["current_pincode"])
            await page.locator("#ctl00_ContentPlaceHolder1_txtVehicleNo").fill(row["vehicle_number"])

            if row.get("trans_doc_no") and await page.locator("#ctl00_ContentPlaceHolder1_txtTransDocNo").count() > 0:
                await page.locator("#ctl00_ContentPlaceHolder1_txtTransDocNo").fill(row["trans_doc_no"])

            await page.locator("#txtDistance").fill(str(row["remaining_distance"]))

            submit_btn = page.locator("#btnsbmt")
            await submit_btn.scroll_into_view_if_needed()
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

            if dialog_messages:
                msg = dialog_messages[-1].strip()
                if any(w in msg.lower() for w in ("error", "invalid", "fail", "cannot", "not eligible")):
                    return "failed", msg
                return "submitted", msg

            if "ewbextension.aspx" not in page.url.lower():
                return "submitted", "Extension submitted; verifying updated validity."

            for err_sel in ("#ctl00_ContentPlaceHolder1_lbl_error", "#lbl_error", ".alert-danger"):
                loc = page.locator(err_sel).first
                if await loc.count() > 0 and await loc.is_visible():
                    txt = (await loc.inner_text()).strip()
                    if txt:
                        return "failed", txt

            return "uncertain", "Uncertain portal response; verifying validity before marking status."
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def execute_extensions(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
        validated_rows: List[Dict[str, Any]],
    ) -> Tuple[EwayExtensionJob, List[EwayBillExtension]]:
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        job = EwayExtensionJob(
            gst_account_id=account.id,
            status="running",
            total_records=len(validated_rows),
            started_at=datetime.now(timezone.utc),
        )
        db.add(job)
        await db.flush()

        models: List[EwayBillExtension] = []
        for row in validated_rows:
            m = EwayBillExtension(
                job_id=job.id,
                gst_account_id=account.id,
                ewb_number=row["ewb_number"],
                previous_validity=row.get("existing_validity") or None,
                previous_vehicle=row.get("vehicle_number") or None,
                requested_vehicle=row["vehicle_number"],
                current_place=row["current_place"],
                current_pincode=row["current_pincode"],
                current_state=row["current_state"],
                destination_pincode=row.get("destination_pincode") or None,
                original_distance=row.get("original_distance") or None,
                remaining_distance=row["remaining_distance"],
                reason_code=row["reason_code"],
                reason_label=row["reason_label"],
                remarks=row["remarks"],
                consignment_status=row["consignment_status"],
                transit_type=row["transit_type"],
                transport_mode=row["transport_mode"],
                vehicle_type=row["vehicle_type"],
                trans_doc_no=row.get("trans_doc_no") or None,
                trans_doc_date=row.get("trans_doc_date") or None,
                execution_status="pending",
            )
            db.add(m)
            models.append(m)

        await db.commit()
        await db.refresh(job)
        for m in models:
            await db.refresh(m)

        total = len(models)
        self._cancelled_jobs.discard(job.id)

        try:
            for idx, ext in enumerate(models, start=1):
                if job.id in self._cancelled_jobs:
                    ext.execution_status = "skipped"
                    ext.portal_response = "Cancelled by user."
                    job.skipped_records += 1
                    continue

                ext.execution_status = "processing"
                await db.commit()
                await ws_manager.broadcast(
                    "extension",
                    {
                        "event": "row_started",
                        "job_id": job.id,
                        "ewb_number": ext.ewb_number,
                        "completed": idx - 1,
                        "total": total,
                    },
                )

                row_dict = validated_rows[idx - 1]
                try:
                    sub_status, msg = await self._submit_single_extension(session.page, row_dict)
                    if sub_status == "failed":
                        ext.execution_status = "failed"
                        ext.portal_response = msg
                        job.failed_records += 1
                    else:
                        # Verify updated validity via EBPrint.aspx?cal=1 (never blindly trust submit)
                        post_info = await self._fetch_print_details(session.page, ext.ewb_number)
                        new_val = post_info.get("valid_until", "")
                        ext.new_validity = new_val or None

                        if post_info.get("found") and (
                            sub_status == "submitted" or (new_val and new_val != ext.previous_validity)
                        ):
                            ext.execution_status = "verified_success"
                            ext.portal_response = msg
                            ext.verified_at = datetime.now(timezone.utc)
                            job.succeeded_records += 1

                            master = await db.scalar(
                                select(EwayBill).where(
                                    EwayBill.gst_account_id == account.id,
                                    EwayBill.ewb_number == ext.ewb_number,
                                )
                            )
                            if master is not None:
                                dt = parse_indian_datetime(new_val)
                                if dt is not None:
                                    master.valid_until = dt
                                master.last_synced_at = datetime.now(timezone.utc)
                        else:
                            ext.execution_status = "uncertain" if sub_status == "uncertain" else "failed"
                            ext.portal_response = msg
                            job.failed_records += 1

                    await db.commit()
                except AppException as exc:
                    if exc.code == "SESSION_EXPIRED":
                        await session_manager.close_session(session.session_id)
                        ext.execution_status = "failed"
                        ext.portal_response = exc.message
                        job.failed_records += 1
                        for rem in models[idx:]:
                            rem.execution_status = "skipped"
                            rem.portal_response = "Skipped due to portal session expiry."
                            job.skipped_records += 1
                        job.status = "paused_session_expired"
                        await db.commit()
                        await ws_manager.broadcast(
                            "extension",
                            {"event": "session_expired", "job_id": job.id, "message": exc.message},
                        )
                        raise
                    ext.execution_status = "failed"
                    ext.portal_response = exc.message
                    job.failed_records += 1
                    await db.commit()
                except Exception as exc:
                    logger.warning("Extension error for EWB %s: %s", ext.ewb_number, exc)
                    ext.execution_status = "failed"
                    ext.portal_response = str(exc)
                    job.failed_records += 1
                    await db.commit()

                await ws_manager.broadcast(
                    "extension",
                    {
                        "event": "row_finished",
                        "job_id": job.id,
                        "ewb_number": ext.ewb_number,
                        "execution_status": ext.execution_status,
                        "new_validity": ext.new_validity,
                        "portal_response": ext.portal_response,
                        "completed": idx,
                        "total": total,
                    },
                )
                await asyncio.sleep(0.8)

            if job.id in self._cancelled_jobs:
                job.status = "cancelled"
            elif job.failed_records > 0:
                job.status = "partial"
            else:
                job.status = "completed"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(job)
            return job, models
        finally:
            self._cancelled_jobs.discard(job.id)


extend_service = ExtendService()
