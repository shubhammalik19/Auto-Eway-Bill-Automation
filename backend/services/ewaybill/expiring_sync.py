"""Fetch, parse, and sync expiring E-Way Bills from ConsReport_New.aspx."""

import csv
from datetime import date, datetime, timezone
import io
import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
from fastapi import status
import openpyxl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.exceptions import AppException
from models.account import GstAccount
from models.eway_bill import EwayBill, EwaySyncLog
from routers.ws import ws_manager
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)

CONS_REPORT_URL = "https://ewaybillgst.gov.in/Reports/ConsReport_New.aspx"
IST = ZoneInfo("Asia/Kolkata")

HEADER_MAP: Dict[str, str] = {
    "ewb no": "ewb_number",
    "ewb number": "ewb_number",
    "eway bill no": "ewb_number",
    "e way bill no": "ewb_number",
    "date": "ewb_date",
    "ewb date": "ewb_date",
    "generator id": "generator_id",
    "supply type": "supply_type",
    "doc no": "doc_number",
    "document no": "doc_number",
    "doc date": "doc_date",
    "document date": "doc_date",
    "from gstin info": "from_gstin_info",
    "to gstin info": "to_gstin_info",
    "status": "status",
    "valid untill": "valid_until",
    "valid until": "valid_until",
    "source": "source",
}

DATE_FORMATS = (
    "%d/%m/%Y %I:%M:%S %p",
    "%d/%m/%Y %I:%M %p",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%m-%Y %I:%M:%S %p",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)


def _normalize_header(header: Any) -> str:
    text = str(header or "").strip().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _clean_cell(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def extract_pincode(text: Optional[str]) -> Optional[str]:
    """Extract a 6-digit Indian PIN code when reliably identifiable, preserving original text."""
    if not text:
        return None
    matches = re.findall(r"(?<![A-Za-z0-9])([1-9][0-9]{5})(?![A-Za-z0-9])", text)
    return matches[-1] if matches else None


def parse_indian_datetime(value: Any) -> Optional[datetime]:
    """Parse Indian date/datetime strings (DD/MM/YYYY etc.) into timezone-aware IST datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=IST)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=IST)

    raw = _clean_cell(value)
    if not raw or raw in ("-", "NA", "N/A"):
        return None

    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.replace(tzinfo=IST)
        except ValueError:
            continue
    return None


def compute_validity_status(valid_until: Optional[datetime], now_ist: Optional[datetime] = None) -> str:
    """Compute validity status in Asia/Kolkata timezone separately from portal status."""
    if valid_until is None:
        return "unknown"
    ref_now = now_ist or datetime.now(IST)
    today_ist = ref_now.astimezone(IST).date()
    dt_ist = valid_until.replace(tzinfo=IST) if valid_until.tzinfo is None else valid_until.astimezone(IST)
    valid_date = dt_ist.date()

    if valid_date < today_ist:
        return "expired"
    if valid_date == today_ist:
        return "expiring_today"
    return "valid"


def detect_file_format(raw_bytes: bytes) -> str:
    """Inspect downloaded file content to determine whether it is XLSX, HTML, or CSV."""
    stripped = raw_bytes.lstrip()
    if stripped.startswith(b"PK\x03\x04"):
        return "xlsx"
    head_lower = stripped[:1024].lower()
    if b"<html" in head_lower or b"<!doctype" in head_lower or b"<table" in head_lower:
        return "html"
    return "csv"


def _rows_to_records(rows: List[List[Any]]) -> Tuple[List[Dict[str, Any]], int]:
    """Map raw table rows using normalized portal headers and deduplicate by ewb_number."""
    header_idx: Optional[int] = None
    col_mapping: Dict[int, str] = {}

    for idx, row in enumerate(rows[:10]):
        candidate_map: Dict[int, str] = {}
        for col_i, cell in enumerate(row):
            norm = _normalize_header(cell)
            if norm in HEADER_MAP:
                candidate_map[col_i] = HEADER_MAP[norm]
        if "ewb_number" in candidate_map.values():
            header_idx = idx
            col_mapping = candidate_map
            break

    if header_idx is None:
        return [], 0

    records_by_ewb: Dict[str, Dict[str, Any]] = {}
    failed_count = 0

    for row in rows[header_idx + 1 :]:
        if not any(_clean_cell(c) for c in row):
            continue

        mapped: Dict[str, Any] = {}
        for col_i, field_name in col_mapping.items():
            raw_val = row[col_i] if col_i < len(row) else None
            if field_name in ("ewb_date", "doc_date", "valid_until"):
                mapped[field_name] = parse_indian_datetime(raw_val)
            else:
                mapped[field_name] = _clean_cell(raw_val)

        ewb_digits = re.sub(r"\D", "", mapped.get("ewb_number", ""))
        if not ewb_digits:
            failed_count += 1
            continue

        mapped["ewb_number"] = ewb_digits
        mapped["from_pincode"] = extract_pincode(mapped.get("from_gstin_info"))
        mapped["to_pincode"] = extract_pincode(mapped.get("to_gstin_info"))
        records_by_ewb[ewb_digits] = mapped

    return list(records_by_ewb.values()), failed_count


def parse_expiring_report_bytes(raw_bytes: bytes) -> Tuple[str, List[Dict[str, Any]], int]:
    """Detect format and parse CSV, HTML-based Excel, or XLSX report bytes."""
    file_format = detect_file_format(raw_bytes)

    if file_format == "xlsx":
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows = [list(row) for row in ws.iter_rows(values_only=True)]
        wb.close()
        records, failed = _rows_to_records(rows)
        return file_format, records, failed

    if file_format == "html":
        soup = BeautifulSoup(raw_bytes, "html.parser")
        table = soup.find(id="ListOthtable") or soup.find("table")
        rows: List[List[str]] = []
        if table is not None:
            for tr in table.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if cells:
                    rows.append(cells)
        records, failed = _rows_to_records(rows)
        return file_format, records, failed

    text = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text = raw_bytes.decode("utf-8", errors="replace")

    reader = csv.reader(io.StringIO(text, newline=""))
    rows = [row for row in reader]
    records, failed = _rows_to_records(rows)
    return "csv", records, failed


async def get_or_create_gst_account(db: AsyncSession, username: str, gstin: Optional[str] = None) -> GstAccount:
    """Resolve or create the GstAccount row for the authenticated portal username."""
    result = await db.execute(select(GstAccount).where(GstAccount.username == username))
    account = result.scalar_one_or_none()
    if account is None:
        account = GstAccount(
            username=username,
            gstin=gstin,
            display_name=username,
            is_active=True,
            last_login_at=datetime.now(timezone.utc),
        )
        db.add(account)
        await db.flush()
    return account


async def upsert_eway_bills(
    db: AsyncSession,
    gst_account_id: int,
    records: List[Dict[str, Any]],
) -> Tuple[int, int]:
    """Insert new E-Way Bills and update existing ones for gst_account_id without deleting absent rows."""
    if not records:
        return 0, 0

    now = datetime.now(timezone.utc)
    ewb_numbers = [r["ewb_number"] for r in records]
    existing_result = await db.execute(
        select(EwayBill).where(
            EwayBill.gst_account_id == gst_account_id,
            EwayBill.ewb_number.in_(ewb_numbers),
        )
    )
    existing_map: Dict[str, EwayBill] = {
        row.ewb_number: row for row in existing_result.scalars().all()
    }

    inserted = 0
    updated = 0

    for rec in records:
        ewb_no = rec["ewb_number"]
        existing = existing_map.get(ewb_no)
        if existing is None:
            bill = EwayBill(
                gst_account_id=gst_account_id,
                ewb_number=ewb_no,
                ewb_date=rec.get("ewb_date"),
                generator_id=rec.get("generator_id") or None,
                supply_type=rec.get("supply_type") or None,
                doc_number=rec.get("doc_number") or None,
                doc_date=rec.get("doc_date"),
                from_gstin_info=rec.get("from_gstin_info") or None,
                to_gstin_info=rec.get("to_gstin_info") or None,
                from_pincode=rec.get("from_pincode"),
                to_pincode=rec.get("to_pincode"),
                status=rec.get("status") or None,
                valid_until=rec.get("valid_until"),
                source=rec.get("source") or None,
                first_synced_at=now,
                last_synced_at=now,
            )
            db.add(bill)
            inserted += 1
        else:
            existing.ewb_date = rec.get("ewb_date")
            existing.generator_id = rec.get("generator_id") or None
            existing.supply_type = rec.get("supply_type") or None
            existing.doc_number = rec.get("doc_number") or None
            existing.doc_date = rec.get("doc_date")
            existing.from_gstin_info = rec.get("from_gstin_info") or None
            existing.to_gstin_info = rec.get("to_gstin_info") or None
            existing.from_pincode = rec.get("from_pincode")
            existing.to_pincode = rec.get("to_pincode")
            existing.status = rec.get("status") or None
            existing.valid_until = rec.get("valid_until")
            existing.source = rec.get("source") or None
            existing.last_synced_at = now
            updated += 1

    return inserted, updated


class ExpiringSyncService:
    """Orchestrates downloading, parsing, and syncing expiring E-Way Bills."""

    def __init__(self) -> None:
        self._active_syncs: Set[str] = set()

    async def sync_expiring(
        self,
        session: AuthenticatedSession,
        db: AsyncSession,
    ) -> EwaySyncLog:
        sync_key = session.session_id
        if sync_key in self._active_syncs:
            raise AppException(
                message="A sync operation is already in progress for this session.",
                status_code=status.HTTP_409_CONFLICT,
                code="SYNC_ALREADY_RUNNING",
            )

        self._active_syncs.add(sync_key)
        sync_log: Optional[EwaySyncLog] = None
        try:
            try:
                account = await get_or_create_gst_account(db, session.username, session.gstin)
                sync_log = EwaySyncLog(
                    gst_account_id=account.id,
                    sync_started_at=datetime.now(timezone.utc),
                    status="running",
                )
                db.add(sync_log)
                await db.commit()
                await db.refresh(sync_log)
            except Exception as db_exc:
                logger.error("Database unavailable during expiring sync: %s", db_exc)
                raise AppException(
                    message="MySQL database is not connected or migrations have not been run. Check DB credentials in backend/.env and run 'alembic upgrade head'.",
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    code="DATABASE_UNAVAILABLE",
                ) from db_exc

            await ws_manager.broadcast(
                "expiring-sync",
                {"event": "progress", "stage": "navigating", "message": "Opening expiring report on portal..."},
            )

            page = session.page
            await page.goto(CONS_REPORT_URL, wait_until="domcontentloaded", timeout=30000)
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
                    message="Portal requires Mandatory 2FA verification before accessing reports.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="VERIFICATION_REQUIRED",
                )
            if "change_password" in landed_url:
                raise AppException(
                    message="Portal requires updating your expired password on ewaybillgst.gov.in.",
                    status_code=status.HTTP_403_FORBIDDEN,
                    code="PORTAL_PASSWORD_CHANGE_REQUIRED",
                )

            export_btn = page.locator("#ctl00_ContentPlaceHolder1_btn_export_excel_exp")
            await export_btn.wait_for(state="visible", timeout=20000)

            # Prevent fixed portal footer from intercepting pointer events on the export button
            await page.evaluate(
                """() => {
                    document.body.style.zoom = '0.75';
                    const footer = document.querySelector('.page-footer');
                    if (footer) footer.style.display = 'none';
                }"""
            )
            await export_btn.scroll_into_view_if_needed()

            await ws_manager.broadcast(
                "expiring-sync",
                {"event": "progress", "stage": "downloading", "message": "Exporting report from portal..."},
            )

            async with page.expect_download(timeout=30000) as download_info:
                await export_btn.click()
            download = await download_info.value

            exports_dir = settings.storage_dir / "exports"
            exports_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            target_path = exports_dir / f"expiring_{account.id}_{ts}_{download.suggested_filename}"
            await download.save_as(str(target_path))
            raw_bytes = target_path.read_bytes()

            await ws_manager.broadcast(
                "expiring-sync",
                {"event": "progress", "stage": "parsing", "message": "Parsing exported report..."},
            )
            file_format, records, failed_records = parse_expiring_report_bytes(raw_bytes)

            await ws_manager.broadcast(
                "expiring-sync",
                {
                    "event": "progress",
                    "stage": "saving",
                    "message": f"Syncing {len(records)} records to database...",
                },
            )
            inserted, updated = await upsert_eway_bills(db, account.id, records)

            sync_log.file_format = file_format
            sync_log.total_records = len(records) + failed_records
            sync_log.inserted_records = inserted
            sync_log.updated_records = updated
            sync_log.failed_records = failed_records
            sync_log.status = "completed"
            sync_log.sync_completed_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(sync_log)

            await ws_manager.broadcast(
                "expiring-sync",
                {
                    "event": "completed",
                    "total": sync_log.total_records,
                    "inserted": inserted,
                    "updated": updated,
                    "failed": failed_records,
                },
            )
            return sync_log
        except AppException as exc:
            if sync_log is not None:
                sync_log.status = "failed"
                sync_log.error_message = exc.message
                sync_log.sync_completed_at = datetime.now(timezone.utc)
                await db.commit()
            await ws_manager.broadcast(
                "expiring-sync",
                {"event": "failed", "message": exc.message},
            )
            raise
        except Exception as exc:
            logger.exception("Expiring E-Way Bill sync failed")
            if sync_log is not None:
                sync_log.status = "failed"
                sync_log.error_message = str(exc)
                sync_log.sync_completed_at = datetime.now(timezone.utc)
                await db.commit()
            await ws_manager.broadcast(
                "expiring-sync",
                {"event": "failed", "message": "Failed to sync expiring E-Way Bills."},
            )
            raise AppException(
                message=f"Failed to sync expiring E-Way Bills: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="SYNC_FAILED",
            ) from exc
        finally:
            self._active_syncs.discard(sync_key)


expiring_sync_service = ExpiringSyncService()

