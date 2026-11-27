"""Consolidated E-Way Bills date-range batch sync, Playwright scraper, and parser."""

import asyncio
from datetime import date, datetime, timedelta, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from bs4 import BeautifulSoup
from fastapi import status
from playwright.async_api import Dialog, Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import AppException
from models.consolidated_eway_bill import (
    ConsolidatedEwayBill,
    ConsolidatedSyncBatch,
    ConsolidatedSyncJob,
)
from routers.ws import ws_manager
from services.ewaybill.expiring_sync import (
    IST,
    get_or_create_gst_account,
    parse_indian_datetime,
)
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

CONSOLIDATED_REPORT_URL = "https://ewaybillgst.gov.in/Reports/ConsReport.aspx?id=1"
MAX_BATCH_RETRIES = 2
BATCH_DELAY_SECONDS = 1.0


def generate_date_batches(from_date: date, to_date: date) -> List[Tuple[date, date]]:
    """Split a date range into sequential batches of at most 5 calendar days inclusive."""
    today_ist = datetime.now(IST).date()
    if from_date > to_date:
        raise AppException(
            message="From Date cannot be after To Date.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="INVALID_DATE_RANGE",
        )
    if to_date > today_ist:
        raise AppException(
            message="Future dates are not allowed. To Date cannot exceed today (IST).",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="FUTURE_DATE_NOT_ALLOWED",
        )

    batches: List[Tuple[date, date]] = []
    current = from_date
    while current <= to_date:
        end = min(current + timedelta(days=4), to_date)
        batches.append((current, end))
        current = end + timedelta(days=1)
    return batches


def parse_info_record_count(info_text: str) -> Optional[int]:
    """Parse DataTables info text (e.g., 'Showing 1 to 100 of 245 entries') -> 245."""
    if not info_text:
        return None
    match = re.search(r"of\s+([\d,]+)\s+entr", info_text, re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1).replace(",", ""))


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def parse_consolidated_table_html(html: str) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """Parse #ListgenMetable rows and #ListgenMetable_info count using BeautifulSoup."""
    soup = BeautifulSoup(html, "html.parser")
    info_el = soup.find(id="ListgenMetable_info")
    portal_count = parse_info_record_count(info_el.get_text(" ", strip=True) if info_el else "")

    table = soup.find(id="ListgenMetable")
    if table is None:
        return [], portal_count

    tbody = table.find("tbody") or table
    records: List[Dict[str, Any]] = []

    for tr in tbody.find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        first_text = _clean_text(tds[0].get_text(" ", strip=True))
        if "no data available" in first_text.lower() or "no matching records" in first_text.lower():
            continue
        if len(tds) < 5:
            continue

        # Cell 0: Consolidated EWB Number + <span> containing generation date/time
        cell0 = tds[0]
        date_span = cell0.find("span")
        cewb_date_raw = ""
        if date_span is not None:
            cewb_date_raw = _clean_text(date_span.get_text(" ", strip=True))
            date_span.extract()
        cewb_number_raw = _clean_text(cell0.get_text(" ", strip=True))
        cewb_number = re.sub(r"[^\w-]", "", cewb_number_raw)
        if not cewb_number:
            continue

        # Cell 1: From Place and From State separated by <br> or line break
        cell1 = tds[1]
        for br in cell1.find_all("br"):
            br.replace_with("\n")
        place_lines = [_clean_text(line) for line in cell1.get_text("\n").splitlines() if _clean_text(line)]
        from_place = place_lines[0] if len(place_lines) >= 1 else ""
        from_state = place_lines[1] if len(place_lines) >= 2 else ""

        transport_mode = _clean_text(tds[2].get_text(" ", strip=True)) if len(tds) > 2 else ""
        vehicle_number = _clean_text(tds[3].get_text(" ", strip=True)) if len(tds) > 3 else ""
        row_status = _clean_text(tds[4].get_text(" ", strip=True)) if len(tds) > 4 else ""

        records.append(
            {
                "cewb_number": cewb_number,
                "cewb_date": parse_indian_datetime(cewb_date_raw),
                "from_place": from_place,
                "from_state": from_state,
                "transport_mode": transport_mode,
                "vehicle_number": vehicle_number,
                "status": row_status,
            }
        )

    return records, portal_count


async def upsert_consolidated_eway_bills(
    db: AsyncSession,
    gst_account_id: int,
    records: List[Dict[str, Any]],
) -> Tuple[int, int]:
    """Insert new consolidated EWBs and update existing ones without deleting prior records."""
    if not records:
        return 0, 0

    deduped: Dict[str, Dict[str, Any]] = {r["cewb_number"]: r for r in records if r.get("cewb_number")}
    numbers = list(deduped.keys())

    existing_res = await db.execute(
        select(ConsolidatedEwayBill).where(
            ConsolidatedEwayBill.gst_account_id == gst_account_id,
            ConsolidatedEwayBill.cewb_number.in_(numbers),
        )
    )
    existing_map = {row.cewb_number: row for row in existing_res.scalars().all()}

    now = datetime.now(timezone.utc)
    inserted = 0
    updated = 0

    for cewb_no, rec in deduped.items():
        existing = existing_map.get(cewb_no)
        if existing is None:
            db.add(
                ConsolidatedEwayBill(
                    gst_account_id=gst_account_id,
                    cewb_number=cewb_no,
                    cewb_date=rec.get("cewb_date"),
                    from_place=rec.get("from_place") or None,
                    from_state=rec.get("from_state") or None,
                    transport_mode=rec.get("transport_mode") or None,
                    vehicle_number=rec.get("vehicle_number") or None,
                    status=rec.get("status") or None,
                    first_synced_at=now,
                    last_synced_at=now,
                )
            )
            inserted += 1
        else:
            existing.cewb_date = rec.get("cewb_date")
            existing.from_place = rec.get("from_place") or None
            existing.from_state = rec.get("from_state") or None
            existing.transport_mode = rec.get("transport_mode") or None
            existing.vehicle_number = rec.get("vehicle_number") or None
            existing.status = rec.get("status") or None
            existing.last_synced_at = now
            updated += 1

    return inserted, updated


class ConsolidatedSyncService:
    """Orchestrates sequential 5-day batched scraping of ConsReport.aspx?id=1."""

    def __init__(self) -> None:
        self._active_sessions: Set[str] = set()
        self._cancelled_jobs: Set[int] = set()

    def request_cancel(self, job_id: int) -> None:
        self._cancelled_jobs.add(job_id)

    async def _set_date_input(self, page: Page, selector: str, ddmmyyyy: str) -> None:
        """Set ASP.NET datepicker value safely even if input has readonly attribute."""
        await page.locator(selector).wait_for(state="visible", timeout=15000)
        await page.evaluate(
            """([sel, val]) => {
                const el = document.querySelector(sel);
                if (!el) throw new Error('Date input not found: ' + sel);
                el.removeAttribute('readonly');
                el.value = val;
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            [selector, ddmmyyyy],
        )

    async def _scrape_single_batch(
        self,
        page: Page,
        from_dt: date,
        to_dt: date,
    ) -> Tuple[List[Dict[str, Any]], Optional[int]]:
        """Run one <=5 day search on ConsReport.aspx?id=1 and extract all paginated rows."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.dismiss()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(CONSOLIDATED_REPORT_URL, wait_until="domcontentloaded", timeout=30000)
            landed = page.url.lower()
            if "login.aspx" in landed:
                raise AppException(
                    message="Portal session expired. Please re-authenticate and resume.",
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

            await self._set_date_input(page, "#ctl00_ContentPlaceHolder1_txtDate", from_dt.strftime("%d/%m/%Y"))
            await self._set_date_input(page, "#ctl00_ContentPlaceHolder1_txtDate1", to_dt.strftime("%d/%m/%Y"))

            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=25000):
                    await page.locator("#ctl00_ContentPlaceHolder1_btn_submit").click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            if "login.aspx" in page.url.lower():
                raise AppException(
                    message="Portal session expired. Please re-authenticate and resume.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="SESSION_EXPIRED",
                )

            if dialog_messages:
                msg = dialog_messages[-1].strip()
                if "no record" in msg.lower() or "not found" in msg.lower():
                    return [], 0
                raise RuntimeError(f"Portal alert: {msg}")

            table_loc = page.locator("#ListgenMetable")
            if await table_loc.count() == 0:
                body_text = (await page.locator("body").inner_text()).lower()
                if "no record" in body_text or "no data" in body_text:
                    return [], 0
                raise RuntimeError("Result table #ListgenMetable did not load.")

            length_select = page.locator('select[name="ListgenMetable_length"]')
            if await length_select.count() > 0 and await length_select.is_visible():
                await length_select.select_option("100")
                await page.wait_for_timeout(400)

            all_rows: List[Dict[str, Any]] = []
            expected_total: Optional[int] = None
            page_guard = 0

            while page_guard < 200:
                page_guard += 1
                html = await page.content()
                page_rows, portal_count = parse_consolidated_table_html(html)
                if expected_total is None and portal_count is not None:
                    expected_total = portal_count

                all_rows.extend(page_rows)
                if expected_total == 0:
                    return [], 0

                next_btn = page.locator("#ListgenMetable_next")
                if await next_btn.count() == 0:
                    break
                classes = (await next_btn.get_attribute("class")) or ""
                aria_disabled = (await next_btn.get_attribute("aria-disabled")) or ""
                if "disabled" in classes.lower() or aria_disabled.lower() == "true":
                    break

                await next_btn.click()
                await page.wait_for_timeout(350)

            if expected_total is not None and len(all_rows) != expected_total:
                raise RuntimeError(
                    f"Record count mismatch: extracted {len(all_rows)} rows, portal reported {expected_total}."
                )

            return all_rows, expected_total
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def _execute_job_batches(
        self,
        job: ConsolidatedSyncJob,
        batches: List[ConsolidatedSyncBatch],
        session: AuthenticatedSession,
        db: AsyncSession,
    ) -> ConsolidatedSyncJob:
        sync_key = session.session_id
        if sync_key in self._active_sessions:
            raise AppException(
                message="A consolidated sync is already running for this session.",
                status_code=status.HTTP_409_CONFLICT,
                code="SYNC_ALREADY_RUNNING",
            )

        self._active_sessions.add(sync_key)
        self._cancelled_jobs.discard(job.id)
        job.status = "running"
        job.error_message = None
        await db.commit()

        try:
            for batch in batches:
                if batch.status in ("completed", "empty"):
                    continue

                if job.id in self._cancelled_jobs:
                    batch.status = "cancelled"
                    job.status = "cancelled"
                    job.completed_at = datetime.now(timezone.utc)
                    await db.commit()
                    await ws_manager.broadcast(
                        "consolidated-sync",
                        {"event": "cancelled", "job_id": job.id},
                    )
                    return job

                batch.status = "running"
                batch.error_message = None
                await db.commit()
                await ws_manager.broadcast(
                    "consolidated-sync",
                    {
                        "event": "batch_started",
                        "job_id": job.id,
                        "batch_id": batch.id,
                        "batch_index": batch.batch_index,
                        "from_date": batch.batch_from_date.isoformat(),
                        "to_date": batch.batch_to_date.isoformat(),
                    },
                )

                last_error: Optional[str] = None
                succeeded = False

                for attempt in range(1, MAX_BATCH_RETRIES + 2):
                    batch.attempts += 1
                    try:
                        rows, portal_count = await self._scrape_single_batch(
                            session.page,
                            batch.batch_from_date,
                            batch.batch_to_date,
                        )
                        inserted, updated = await upsert_consolidated_eway_bills(
                            db, job.gst_account_id, rows
                        )
                        batch.portal_record_count = portal_count if portal_count is not None else len(rows)
                        batch.fetched_count = len(rows)
                        batch.inserted_count = inserted
                        batch.updated_count = updated
                        batch.status = "empty" if len(rows) == 0 else "completed"
                        batch.completed_at = datetime.now(timezone.utc)

                        job.completed_batches += 1
                        job.total_fetched += len(rows)
                        job.inserted_records += inserted
                        job.updated_records += updated
                        await db.commit()
                        succeeded = True
                        break
                    except AppException as exc:
                        if exc.code == "SESSION_EXPIRED":
                            await session_manager.close_session(session.session_id)
                            batch.status = "failed"
                            batch.error_message = exc.message
                            job.status = "paused_session_expired"
                            job.error_message = exc.message
                            await db.commit()
                            await ws_manager.broadcast(
                                "consolidated-sync",
                                {"event": "session_expired", "job_id": job.id, "message": exc.message},
                            )
                            raise
                        last_error = exc.message
                        break
                    except Exception as exc:
                        last_error = str(exc)
                        logger.warning(
                            "Consolidated batch %s (%s to %s) attempt %d failed: %s",
                            batch.id,
                            batch.batch_from_date,
                            batch.batch_to_date,
                            attempt,
                            exc,
                        )
                        if attempt <= MAX_BATCH_RETRIES:
                            await asyncio.sleep(1.5 * attempt)

                if not succeeded:
                    batch.status = "failed"
                    batch.error_message = last_error or "Unknown batch error"
                    job.failed_batches += 1
                    await db.commit()

                await ws_manager.broadcast(
                    "consolidated-sync",
                    {
                        "event": "batch_finished",
                        "job_id": job.id,
                        "batch_id": batch.id,
                        "status": batch.status,
                        "fetched": batch.fetched_count,
                        "inserted": batch.inserted_count,
                        "updated": batch.updated_count,
                        "completed_batches": job.completed_batches,
                        "total_batches": job.total_batches,
                    },
                )
                await asyncio.sleep(BATCH_DELAY_SECONDS)

            # Recompute final job status from all batches
            all_batches_res = await db.execute(
                select(ConsolidatedSyncBatch).where(ConsolidatedSyncBatch.job_id == job.id)
            )
            all_batches = all_batches_res.scalars().all()
            failed_count = sum(1 for b in all_batches if b.status == "failed")
            completed_count = sum(1 for b in all_batches if b.status in ("completed", "empty"))
            job.completed_batches = completed_count
            job.failed_batches = failed_count
            job.status = "partial" if failed_count > 0 else "completed"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(job)

            await ws_manager.broadcast(
                "consolidated-sync",
                {"event": "job_finished", "job_id": job.id, "status": job.status},
            )
            return job
        finally:
            self._active_sessions.discard(sync_key)
            self._cancelled_jobs.discard(job.id)

    async def start_sync(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
        from_date: date,
        to_date: date,
    ) -> ConsolidatedSyncJob:
        date_batches = generate_date_batches(from_date, to_date)
        account = await get_or_create_gst_account(db, session.username, session.gstin)

        job = ConsolidatedSyncJob(
            gst_account_id=account.id,
            range_from=from_date,
            range_to=to_date,
            status="running",
            total_batches=len(date_batches),
            started_at=datetime.now(timezone.utc),
        )
        db.add(job)
        await db.flush()

        batch_models: List[ConsolidatedSyncBatch] = []
        for idx, (b_from, b_to) in enumerate(date_batches, start=1):
            b = ConsolidatedSyncBatch(
                job_id=job.id,
                batch_index=idx,
                batch_from_date=b_from,
                batch_to_date=b_to,
                status="pending",
            )
            db.add(b)
            batch_models.append(b)

        await db.commit()
        await db.refresh(job)
        for b in batch_models:
            await db.refresh(b)

        return await self._execute_job_batches(job, batch_models, session, db)

    async def retry_job(
        self,
        job_id: int,
        session: AuthenticatedSession,
        db: AsyncSession,
    ) -> ConsolidatedSyncJob:
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        job_res = await db.execute(
            select(ConsolidatedSyncJob).where(
                ConsolidatedSyncJob.id == job_id,
                ConsolidatedSyncJob.gst_account_id == account.id,
            )
        )
        job = job_res.scalar_one_or_none()
        if job is None:
            raise AppException(
                message="Sync job not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="JOB_NOT_FOUND",
            )

        batches_res = await db.execute(
            select(ConsolidatedSyncBatch)
            .where(ConsolidatedSyncBatch.job_id == job.id)
            .order_by(ConsolidatedSyncBatch.batch_index)
        )
        batches = list(batches_res.scalars().all())
        for b in batches:
            if b.status in ("failed", "cancelled"):
                b.status = "pending"
                b.error_message = None

        return await self._execute_job_batches(job, batches, session, db)


consolidated_sync_service = ConsolidatedSyncService()
