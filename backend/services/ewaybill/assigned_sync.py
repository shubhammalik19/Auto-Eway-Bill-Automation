"""Assigned E-Way Bills — All States Bulk Sync service using Playwright."""

import asyncio
from datetime import date, datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import status
from playwright.async_api import Dialog, Page
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.exceptions import AppException
from models.assigned_sync import AssignedSyncBatch, AssignedSyncJob
from routers.ws import ws_manager
from services.ewaybill.consolidated_sync import generate_date_batches, parse_info_record_count
from services.ewaybill.expiring_sync import (
    get_or_create_gst_account,
    parse_expiring_report_bytes,
    upsert_eway_bills,
)
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

ASSIGNED_REPORT_URL = "https://ewaybillgst.gov.in/Reports/ConsReport_assignTrn.aspx"
MAX_BATCH_RETRIES = 2
BATCH_DELAY_SECONDS = 1.0


class AssignedSyncService:
    """Orchestrates sequential state-group x 5-day batch sync on ConsReport_assignTrn.aspx."""

    def __init__(self) -> None:
        self._active_sessions: Set[str] = set()
        self._cancelled_jobs: Set[int] = set()

    def request_cancel(self, job_id: int) -> None:
        self._cancelled_jobs.add(job_id)

    async def _check_portal_gate(self, page: Page) -> None:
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

    async def fetch_state_groups(self, session: AuthenticatedSession) -> List[Dict[str, str]]:
        """Dynamically extract all valid state group options (excluding value '0') from the portal."""
        page = session.page
        await page.goto(ASSIGNED_REPORT_URL, wait_until="domcontentloaded", timeout=30000)
        await self._check_portal_gate(page)

        ddl = page.locator("#ctl00_ContentPlaceHolder1_ddl_gstinstcode")
        await ddl.wait_for(state="visible", timeout=15000)

        options = await ddl.evaluate(
            """el => Array.from(el.options).map(o => ({
                value: (o.value || '').trim(),
                name: (o.textContent || '').trim()
            })).filter(o => o.value && o.value !== '0')"""
        )
        return options

    async def _set_date_input(self, page: Page, selector: str, ddmmyyyy: str) -> None:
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

    async def _extract_paginated_table_fallback(self, page: Page) -> List[Dict[str, Any]]:
        """Fallback: extract paginated rows from #ListOthtable across #ListOthtable_next pages."""
        all_rows: Dict[str, Dict[str, Any]] = {}
        expected_total: Optional[int] = None
        page_guard = 0

        while page_guard < 200:
            page_guard += 1
            html = await page.content()
            _, page_records, _ = parse_expiring_report_bytes(html.encode("utf-8"))
            for rec in page_records:
                all_rows[rec["ewb_number"]] = rec

            if expected_total is None:
                info_loc = page.locator("#ListOthtable_info")
                if await info_loc.count() > 0:
                    expected_total = parse_info_record_count(await info_loc.inner_text())
                    if expected_total == 0:
                        return []

            next_btn = page.locator("#ListOthtable_next")
            if await next_btn.count() == 0:
                break
            classes = (await next_btn.get_attribute("class")) or ""
            aria_disabled = (await next_btn.get_attribute("aria-disabled")) or ""
            if "disabled" in classes.lower() or aria_disabled.lower() == "true":
                break

            await next_btn.click()
            await page.wait_for_timeout(350)

        return list(all_rows.values())

    async def _run_single_batch(
        self,
        page: Page,
        account_id: int,
        state_value: str,
        date_basis: str,
        from_dt: date,
        to_dt: date,
    ) -> List[Dict[str, Any]]:
        """Execute one state-group + <=5 day batch on ConsReport_assignTrn.aspx."""
        dialog_messages: List[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.dismiss()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.goto(ASSIGNED_REPORT_URL, wait_until="domcontentloaded", timeout=30000)
            await self._check_portal_gate(page)

            # 1. Select Date Basis radio (triggers ASP.NET postback if AutoPostBack=True)
            radio_selector = (
                "#ctl00_ContentPlaceHolder1_rdnDateBased_0"
                if date_basis == "ewb_date"
                else "#ctl00_ContentPlaceHolder1_rdnDateBased_1"
            )
            radio = page.locator(radio_selector)
            await radio.wait_for(state="visible", timeout=15000)
            if not await radio.is_checked():
                try:
                    async with page.expect_navigation(wait_until="domcontentloaded", timeout=8000):
                        await radio.click()
                except Exception:
                    await page.wait_for_load_state("domcontentloaded", timeout=5000)

            # 2. Select State Group dropdown (waits for ASP.NET postback if triggered)
            ddl = page.locator("#ctl00_ContentPlaceHolder1_ddl_gstinstcode")
            await ddl.wait_for(state="visible", timeout=15000)
            current_val = await ddl.input_value()
            if current_val != state_value:
                try:
                    async with page.expect_navigation(wait_until="domcontentloaded", timeout=8000):
                        await ddl.select_option(state_value)
                except Exception:
                    await page.wait_for_load_state("domcontentloaded", timeout=5000)

            await page.wait_for_timeout(300)
            if await ddl.input_value() != state_value:
                await ddl.select_option(state_value)
                await page.wait_for_timeout(400)

            # 3. Fill From Date & To Date in DD/MM/YYYY and click Go
            await self._set_date_input(page, "#ctl00_ContentPlaceHolder1_txtDate", from_dt.strftime("%d/%m/%Y"))
            await self._set_date_input(page, "#ctl00_ContentPlaceHolder1_txtDate1", to_dt.strftime("%d/%m/%Y"))

            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=25000):
                    await page.locator("#ctl00_ContentPlaceHolder1_btn_submit").click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            await self._check_portal_gate(page)

            if dialog_messages:
                msg = dialog_messages[-1].strip()
                if "no record" in msg.lower() or "not found" in msg.lower():
                    return []
                raise RuntimeError(f"Portal alert: {msg}")

            table_loc = page.locator("#ListOthtable")
            export_btn = page.locator("#ctl00_ContentPlaceHolder1_btn_export_excel_exp")

            if await table_loc.count() == 0 and await export_btn.count() == 0:
                body_text = (await page.locator("body").inner_text()).lower()
                if "no record" in body_text or "no data" in body_text:
                    return []
                raise RuntimeError("Neither #ListOthtable nor export button appeared after search.")

            # Check if table explicitly shows 0 entries
            info_loc = page.locator("#ListOthtable_info")
            if await info_loc.count() > 0:
                cnt = parse_info_record_count(await info_loc.inner_text())
                if cnt == 0:
                    return []

            # Primary: download exported report
            if await export_btn.count() > 0 and await export_btn.is_visible():
                try:
                    await page.evaluate(
                        """() => {
                            document.body.style.zoom = '0.75';
                            const footer = document.querySelector('.page-footer');
                            if (footer) footer.style.display = 'none';
                        }"""
                    )
                    await export_btn.scroll_into_view_if_needed()
                    async with page.expect_download(timeout=30000) as download_info:
                        await export_btn.click()
                    download = await download_info.value

                    exports_dir = settings.storage_dir / "exports"
                    exports_dir.mkdir(parents=True, exist_ok=True)
                    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                    target_path = exports_dir / f"assigned_{account_id}_{state_value}_{ts}_{download.suggested_filename}"
                    await download.save_as(str(target_path))
                    raw_bytes = target_path.read_bytes()
                    _, records, _ = parse_expiring_report_bytes(raw_bytes)
                    return records
                except Exception as export_exc:
                    logger.warning(
                        "Export download failed for state=%s (%s to %s), falling back to table: %s",
                        state_value,
                        from_dt,
                        to_dt,
                        export_exc,
                    )

            # Fallback: paginated #ListOthtable extraction
            if await table_loc.count() > 0:
                return await self._extract_paginated_table_fallback(page)

            return []
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass

    async def _execute_job_batches(
        self,
        job: AssignedSyncJob,
        batches: List[AssignedSyncBatch],
        session: AuthenticatedSession,
        db: AsyncSession,
    ) -> AssignedSyncJob:
        sync_key = session.session_id
        if sync_key in self._active_sessions:
            raise AppException(
                message="An assigned E-Way Bill sync is already running for this session.",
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
                        "assigned-sync",
                        {"event": "cancelled", "job_id": job.id},
                    )
                    return job

                batch.status = "running"
                batch.started_at = datetime.now(timezone.utc)
                batch.error_message = None
                await db.commit()

                await ws_manager.broadcast(
                    "assigned-sync",
                    {
                        "event": "batch_started",
                        "job_id": job.id,
                        "batch_id": batch.id,
                        "batch_index": batch.batch_index,
                        "total_batches": job.total_batches,
                        "state_group_name": batch.state_group_name,
                        "from_date": batch.batch_from_date.isoformat(),
                        "to_date": batch.batch_to_date.isoformat(),
                    },
                )

                last_error: Optional[str] = None
                succeeded = False

                for attempt in range(1, MAX_BATCH_RETRIES + 2):
                    if attempt > 1:
                        batch.retry_count += 1
                    try:
                        records = await self._run_single_batch(
                            page=session.page,
                            account_id=job.gst_account_id,
                            state_value=batch.state_group_value,
                            date_basis=batch.date_basis,
                            from_dt=batch.batch_from_date,
                            to_dt=batch.batch_to_date,
                        )
                        inserted, updated = await upsert_eway_bills(db, job.gst_account_id, records)
                        batch.records_fetched = len(records)
                        batch.records_inserted = inserted
                        batch.records_updated = updated
                        batch.status = "empty" if len(records) == 0 else "completed"
                        batch.completed_at = datetime.now(timezone.utc)

                        job.completed_batches += 1
                        job.total_fetched += len(records)
                        job.records_inserted += inserted
                        job.records_updated += updated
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
                                "assigned-sync",
                                {"event": "session_expired", "job_id": job.id, "message": exc.message},
                            )
                            raise
                        last_error = exc.message
                        break
                    except Exception as exc:
                        last_error = str(exc)
                        logger.warning(
                            "Assigned batch %s (%s: %s to %s) attempt %d failed: %s",
                            batch.id,
                            batch.state_group_name,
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
                    batch.completed_at = datetime.now(timezone.utc)
                    job.failed_batches += 1
                    await db.commit()

                await ws_manager.broadcast(
                    "assigned-sync",
                    {
                        "event": "batch_finished",
                        "job_id": job.id,
                        "batch_id": batch.id,
                        "status": batch.status,
                        "state_group_name": batch.state_group_name,
                        "completed_batches": job.completed_batches,
                        "total_batches": job.total_batches,
                        "total_fetched": job.total_fetched,
                        "records_inserted": job.records_inserted,
                        "records_updated": job.records_updated,
                    },
                )
                await asyncio.sleep(BATCH_DELAY_SECONDS)

            all_res = await db.execute(
                select(AssignedSyncBatch).where(AssignedSyncBatch.sync_job_id == job.id)
            )
            all_batches = all_res.scalars().all()
            failed_count = sum(1 for b in all_batches if b.status == "failed")
            completed_count = sum(1 for b in all_batches if b.status in ("completed", "empty"))
            job.completed_batches = completed_count
            job.failed_batches = failed_count
            job.status = "partial" if failed_count > 0 else "completed"
            job.completed_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(job)

            await ws_manager.broadcast(
                "assigned-sync",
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
        date_basis: str,
        state_groups: List[Dict[str, str]],
    ) -> AssignedSyncJob:
        if not state_groups:
            raise AppException(
                message="Please select at least one state group.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="NO_STATES_SELECTED",
            )

        date_batches = generate_date_batches(from_date, to_date)
        account = await get_or_create_gst_account(db, session.username, session.gstin)

        planned_pairs = [
            (sg, b_from, b_to)
            for sg in state_groups
            for (b_from, b_to) in date_batches
        ]

        job = AssignedSyncJob(
            gst_account_id=account.id,
            date_basis=date_basis,
            range_from=from_date,
            range_to=to_date,
            status="running",
            total_batches=len(planned_pairs),
            started_at=datetime.now(timezone.utc),
        )
        db.add(job)
        await db.flush()

        batch_models: List[AssignedSyncBatch] = []
        for idx, (sg, b_from, b_to) in enumerate(planned_pairs, start=1):
            b = AssignedSyncBatch(
                sync_job_id=job.id,
                batch_index=idx,
                state_group_value=sg["value"],
                state_group_name=sg["name"],
                date_basis=date_basis,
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

    async def resume_or_retry_job(
        self,
        job_id: int,
        session: AuthenticatedSession,
        db: AsyncSession,
    ) -> AssignedSyncJob:
        account = await get_or_create_gst_account(db, session.username, session.gstin)
        job_res = await db.execute(
            select(AssignedSyncJob).where(
                AssignedSyncJob.id == job_id,
                AssignedSyncJob.gst_account_id == account.id,
            )
        )
        job = job_res.scalar_one_or_none()
        if job is None:
            raise AppException(
                message="Assigned sync job not found.",
                status_code=status.HTTP_404_NOT_FOUND,
                code="JOB_NOT_FOUND",
            )

        batches_res = await db.execute(
            select(AssignedSyncBatch)
            .where(AssignedSyncBatch.sync_job_id == job.id)
            .order_by(AssignedSyncBatch.batch_index)
        )
        batches = list(batches_res.scalars().all())
        for b in batches:
            if b.status in ("failed", "cancelled"):
                b.status = "pending"
                b.error_message = None

        return await self._execute_job_batches(job, batches, session, db)


assigned_sync_service = AssignedSyncService()

