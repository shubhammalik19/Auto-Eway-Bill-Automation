"""E-Way Bill view, print, and PDF download service using Playwright."""

import io
import logging
from typing import List
import zipfile

from fastapi import status
from playwright.async_api import Dialog

from core.config import settings
from core.exceptions import AppException
from services.ewaybill.fetch import EBPRINT_URL
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)


class PrintService:
    """Exports E-Way Bill documents as PDFs from EBPrint.aspx?cal=1."""

    async def _render_ewb_pdf_bytes(
        self,
        session: AuthenticatedSession,
        ewb_no: str,
        detailed: bool = False,
    ) -> bytes:
        page = session.page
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

            if "login.aspx" in landed_url:
                await session_manager.close_session(session.session_id)
                raise AppException(
                    message="Your E-Way Bill portal session has expired. Please log in again.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )
            if "mandatory2fa" in landed_url:
                raise AppException(
                    message="Portal requires Mandatory 2FA verification before downloading PDFs.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="VERIFICATION_REQUIRED",
                )
            if "change_password" in landed_url:
                raise AppException(
                    message="The E-Way Bill portal redirected to Account/change_password.aspx. Please update your expired portal password on ewaybillgst.gov.in.",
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

            details_table = page.locator("#ctl00_ContentPlaceHolder1_table_details")
            if await details_table.count() == 0:
                err_msg = dialog_messages[-1].strip() if dialog_messages else f"E-Way Bill {ewb_no} not found."
                raise AppException(
                    message=err_msg,
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="EWB_NOT_FOUND",
                )

            if detailed:
                detail_btn = page.locator("#ctl00_ContentPlaceHolder1_btn_detail")
                if await detail_btn.count() > 0 and await detail_btn.is_visible():
                    try:
                        async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                            await detail_btn.click()
                    except Exception:
                        await page.wait_for_load_state("domcontentloaded", timeout=10000)

            # Hide portal chrome/buttons so only the printable E-Way Bill appears in the PDF
            await page.add_style_tag(
                content="""
                @media print {
                    header, .header, .modultitle, .page-footer, .printbtntr, .btnprint, #ctl00_ContentPlaceHolder1_srcdata {
                        display: none !important;
                    }
                }
                """
            )
            await page.emulate_media(media="print")
            pdf_bytes = await page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"},
            )
            await page.emulate_media(media="screen")

            pdf_dir = settings.storage_dir / "pdfs"
            pdf_dir.mkdir(parents=True, exist_ok=True)
            (pdf_dir / f"ewb_{ewb_no}.pdf").write_bytes(pdf_bytes)
            return pdf_bytes
        finally:
            try:
                await page.emulate_media(media="screen")
            except Exception:
                pass
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def download_pdf(
        self,
        session: AuthenticatedSession,
        ewb_no: str,
        detailed: bool = False,
    ) -> bytes:
        return await self._render_ewb_pdf_bytes(session=session, ewb_no=ewb_no, detailed=detailed)

    async def download_bulk_zip(
        self,
        session: AuthenticatedSession,
        ewb_numbers: List[str],
        detailed: bool = False,
    ) -> bytes:
        buffer = io.BytesIO()
        errors: List[str] = []

        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for ewb_no in ewb_numbers:
                try:
                    pdf_bytes = await self._render_ewb_pdf_bytes(
                        session=session,
                        ewb_no=ewb_no,
                        detailed=detailed,
                    )
                    zf.writestr(f"ewb_{ewb_no}.pdf", pdf_bytes)
                except AppException as exc:
                    if exc.status_code in (401, 403):
                        raise
                    errors.append(f"{ewb_no}: {exc.message}")
                except Exception as exc:
                    logger.warning("Failed to generate PDF for %s: %s", ewb_no, exc)
                    errors.append(f"{ewb_no}: {exc}")

            if errors:
                zf.writestr("errors.txt", "\n".join(errors))

        buffer.seek(0)
        return buffer.getvalue()


print_service = PrintService()
