"""E-Way Bill bulk search and HTML parsing service using Playwright and BeautifulSoup."""

import logging
import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
from fastapi import status
from playwright.async_api import Dialog

from core.exceptions import AppException
from routers.ws import ws_manager
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

EBPRINT_URL = "https://ewaybillgst.gov.in/BillGeneration/EBPrint.aspx?cal=1"


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _get_span_text(soup: BeautifulSoup, element_id: str) -> str:
    tag = soup.find(id=element_id)
    return _clean_text(tag.get_text(" ", strip=True)) if tag else ""


def parse_ebprint_html(html: str, requested_ewb: str) -> Dict[str, Any]:
    """Parse EBPrint.aspx?cal=1 response HTML using BeautifulSoup."""
    soup = BeautifulSoup(html, "html.parser")
    details_table = soup.find(id="ctl00_ContentPlaceHolder1_table_details")

    if details_table is None:
        error_msg = ""
        for err_id in (
            "ctl00_ContentPlaceHolder1_lbl_error",
            "ctl00_ContentPlaceHolder1_lblError",
            "lbl_error",
            "lblMessage",
        ):
            text = _get_span_text(soup, err_id)
            if text:
                error_msg = text
                break
        return {
            "ewb_no": requested_ewb,
            "found": False,
            "error": error_msg or "E-Way Bill details not found on portal.",
            "vehicle_history": [],
        }

    ewb_no_raw = _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblBillNoDetails")
    ewb_no_normalized = re.sub(r"\s+", "", ewb_no_raw) or requested_ewb

    vehicle_history: List[Dict[str, str]] = []
    veh_table = soup.find(id="ctl00_ContentPlaceHolder1_GVVehicleDetails")
    if veh_table is not None:
        rows = veh_table.find_all("tr")
        for row in rows[1:]:
            cells = [_clean_text(td.get_text(" ", strip=True)) for td in row.find_all("td")]
            if len(cells) >= 8:
                vehicle_history.append(
                    {
                        "mode": cells[0],
                        "vehicle_no": cells[1],
                        "from_place": cells[2],
                        "entered_date": cells[3],
                        "entered_by": cells[4],
                        "cewb_no": cells[5],
                        "multi_veh_info": cells[6],
                        "portal": cells[7],
                    }
                )

    latest_vehicle = vehicle_history[0]["vehicle_no"] if vehicle_history else ""

    return {
        "ewb_no": ewb_no_normalized,
        "found": True,
        "error": None,
        "ewb_date": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblGenDateDetails"),
        "generated_by": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblGenDetails"),
        "valid_from": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblValidFrom"),
        "valid_until": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblValidTo"),
        "irn": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblIrn"),
        "portal": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblSrc"),
        "supplier_gstin": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lbl_gstnSupplier"),
        "place_of_dispatch": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lbl_placeDispatc"),
        "recipient_gstin": _get_span_text(soup, "ctl00_ContentPlaceHolder1_txtSypplyTo"),
        "place_of_delivery": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblDeli"),
        "document_no": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblDocDet"),
        "document_date": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblDocDt"),
        "transaction_type": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblTransType"),
        "value_of_goods": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblVG"),
        "hsn_code": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblhsncode"),
        "reason_for_transportation": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblTypeDetails"),
        "transporter": _get_span_text(soup, "ctl00_ContentPlaceHolder1_lblTransportor"),
        "latest_vehicle": latest_vehicle,
        "vehicle_history": vehicle_history,
    }


class FetchService:
    """Fetches E-Way Bill details from EBPrint.aspx?cal=1 using the active session."""

    async def bulk_search(
        self,
        session: AuthenticatedSession,
        ewb_numbers: List[str],
    ) -> List[Dict[str, Any]]:
        page = session.page
        results: List[Dict[str, Any]] = []
        total = len(ewb_numbers)

        for index, ewb_no in enumerate(ewb_numbers, start=1):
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
                landed_url = page.url.lower()
                logger.info("EBPrint navigation landed on url=%s", page.url)

                if "login.aspx" in landed_url:
                    await session_manager.close_session(session.session_id)
                    raise AppException(
                        message="Your E-Way Bill portal session has expired. Please log in again.",
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        code="SESSION_EXPIRED",
                    )

                if "mandatory2fa" in landed_url:
                    raise AppException(
                        message="Portal requires Mandatory 2FA verification (Account/Mandatory2FA.aspx) before accessing EBPrint.",
                        status_code=status.HTTP_403_FORBIDDEN,
                        code="VERIFICATION_REQUIRED",
                    )

                if "change_password" in landed_url:
                    raise AppException(
                        message="The E-Way Bill portal redirected to Account/change_password.aspx. Please update your expired portal password on ewaybillgst.gov.in and log in again.",
                        status_code=status.HTTP_403_FORBIDDEN,
                        code="PORTAL_PASSWORD_CHANGE_REQUIRED",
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
                    await session_manager.close_session(session.session_id)
                    raise AppException(
                        message="Your E-Way Bill portal session has expired. Please log in again.",
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        code="SESSION_EXPIRED",
                    )

                html = await page.content()
                parsed = parse_ebprint_html(html, ewb_no)
                if not parsed["found"] and dialog_messages:
                    parsed["error"] = dialog_messages[-1].strip()

                results.append(parsed)
                await ws_manager.broadcast(
                    "bulk-search",
                    {
                        "event": "progress",
                        "completed": index,
                        "total": total,
                        "ewb_no": ewb_no,
                        "found": parsed["found"],
                    },
                )
            except AppException:
                raise
            except Exception as exc:
                logger.warning("Bulk search error for ewb_no=%s: %s", ewb_no, exc)
                results.append(
                    {
                        "ewb_no": ewb_no,
                        "found": False,
                        "error": f"Failed to fetch E-Way Bill: {exc}",
                        "vehicle_history": [],
                    }
                )
            finally:
                try:
                    page.remove_listener("dialog", handle_dialog)
                except Exception:
                    pass

        return results


fetch_service = FetchService()
