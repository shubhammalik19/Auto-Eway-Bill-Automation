import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hmac
import json
import logging
from pathlib import Path
import secrets
from typing import Dict, Optional

from playwright.async_api import BrowserContext, Page

from core.config import settings
from core.security import decrypt_secret, encrypt_secret
from services.ewaybill.browser import browser_manager

logger = logging.getLogger(__name__)

CHALLENGE_TTL_MINUTES = 10


@dataclass
class PendingChallenge:
    """Isolated browser context waiting for manual CAPTCHA + credential submission."""

    challenge_id: str
    challenge_secret: str
    context: BrowserContext
    page: Page
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc) + timedelta(minutes=CHALLENGE_TTL_MINUTES)
    )


@dataclass
class AuthenticatedSession:
    """Isolated Playwright browser context for an authenticated GST portal user."""

    session_id: str
    username: str
    context: BrowserContext
    page: Page
    gstin: Optional[str] = None
    display_name: Optional[str] = None
    status: str = "active"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_verified_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
        + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )


class SessionManager:
    """Tracks isolated Playwright challenges and authenticated portal sessions."""

    def __init__(self) -> None:
        self._challenges: Dict[str, PendingChallenge] = {}
        self._sessions: Dict[str, AuthenticatedSession] = {}
        self._lock = asyncio.Lock()
        self._keepalive_task: Optional[asyncio.Task] = None

    async def register_challenge(
        self,
        context: BrowserContext,
        page: Page,
    ) -> PendingChallenge:
        """Store a new CAPTCHA challenge bound to a secret cookie."""
        await self.cleanup_expired()
        challenge_id = secrets.token_urlsafe(24)
        challenge_secret = secrets.token_urlsafe(32)
        challenge = PendingChallenge(
            challenge_id=challenge_id,
            challenge_secret=challenge_secret,
            context=context,
            page=page,
        )
        async with self._lock:
            self._challenges[challenge_id] = challenge
        return challenge

    async def get_challenge(
        self,
        challenge_id: str,
        challenge_secret: str,
    ) -> Optional[PendingChallenge]:
        """Retrieve a challenge only if both ID and secret match and it has not expired."""
        await self.cleanup_expired()
        async with self._lock:
            challenge = self._challenges.get(challenge_id)
            if challenge is None:
                logger.warning(
                    "Challenge lookup failed: challenge_id=%s not found (active=%d)",
                    challenge_id,
                    len(self._challenges),
                )
                return None
            if not hmac.compare_digest(challenge.challenge_secret, challenge_secret):
                logger.warning("Cross-session challenge access attempt blocked for challenge_id=%s", challenge_id)
                return None
            return challenge

    async def pop_challenge(
        self,
        challenge_id: str,
        challenge_secret: str,
    ) -> Optional[PendingChallenge]:
        """Remove and return a validated challenge."""
        async with self._lock:
            challenge = self._challenges.get(challenge_id)
            if challenge is None:
                return None
            if not hmac.compare_digest(challenge.challenge_secret, challenge_secret):
                return None
            return self._challenges.pop(challenge_id, None)

    async def discard_challenge(self, challenge_id: str) -> None:
        """Close and remove a pending challenge."""
        async with self._lock:
            challenge = self._challenges.pop(challenge_id, None)
        if challenge is not None:
            await browser_manager.close_context(challenge.context)

    def _session_state_path(self, session_id: str) -> Path:
        safe_id = "".join(c for c in session_id if c.isalnum() or c in ("-", "_"))
        return settings.browser_sessions_dir / f"{safe_id}.enc"

    async def _save_session_state(self, session_id: str, context: BrowserContext) -> None:
        """Persist encrypted Playwright storage_state (cookies/localStorage) for restart recovery."""
        try:
            state = await context.storage_state()
            encrypted = encrypt_secret(json.dumps(state))
            self._session_state_path(session_id).write_text(encrypted, encoding="utf-8")
        except Exception as exc:
            logger.warning("Failed to persist session state for %s: %s", session_id, exc)

    def _delete_session_state(self, session_id: str) -> None:
        path = self._session_state_path(session_id)
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass

    async def _restore_session_from_disk(
        self,
        session_id: str,
        username: str,
    ) -> Optional[AuthenticatedSession]:
        """Restore an isolated Playwright BrowserContext from encrypted storage_state."""
        path = self._session_state_path(session_id)
        if not path.exists():
            return None

        context: Optional[BrowserContext] = None
        try:
            encrypted = path.read_text(encoding="utf-8")
            state = json.loads(decrypt_secret(encrypted))
            browser = await browser_manager.start()
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                accept_downloads=True,
                storage_state=state,
            )
            page = await context.new_page()
            await page.goto(
                "https://ewaybillgst.gov.in/mainmenu.aspx",
                wait_until="domcontentloaded",
                timeout=20000,
            )
            if "login.aspx" in page.url.lower():
                logger.info("Saved portal session %s expired on NIC portal", session_id)
                await browser_manager.close_context(context)
                self._delete_session_state(session_id)
                return None

            session = AuthenticatedSession(
                session_id=session_id,
                username=username,
                context=context,
                page=page,
                display_name=username,
            )
            async with self._lock:
                self._sessions[session_id] = session
            logger.info("Restored portal session_id=%s for username='%s'", session_id, username)
            return session
        except Exception as exc:
            logger.warning("Failed to restore session %s from disk: %s", session_id, exc)
            if context is not None:
                await browser_manager.close_context(context)
            return None

    async def promote_to_session(
        self,
        challenge: PendingChallenge,
        username: str,
        gstin: Optional[str] = None,
        display_name: Optional[str] = None,
    ) -> AuthenticatedSession:
        """Promote a verified login challenge into an active portal session."""
        session_id = secrets.token_urlsafe(24)
        session = AuthenticatedSession(
            session_id=session_id,
            username=username,
            context=challenge.context,
            page=challenge.page,
            gstin=gstin,
            display_name=display_name or username,
        )
        async with self._lock:
            self._challenges.pop(challenge.challenge_id, None)
            self._sessions[session_id] = session
        await self._save_session_state(session_id, challenge.context)
        return session

    async def verify_portal_session(
        self,
        session_id: str,
        username: Optional[str] = None,
    ) -> Optional[AuthenticatedSession]:
        """Check whether the internal session and live Playwright portal session are still valid."""
        async with self._lock:
            session = self._sessions.get(session_id)
        if session is None and username:
            session = await self._restore_session_from_disk(session_id, username)
        if session is None:
            logger.warning("verify_portal_session: session_id=%s not found in memory or disk (active=%d)", session_id, len(self._sessions))
            return None

        now = datetime.now(timezone.utc)
        if now >= session.expires_at:
            logger.warning("verify_portal_session: session_id=%s expired by TTL", session_id)
            session.status = "expired"
            await self.close_session(session_id)
            return None

        if session.page.is_closed():
            logger.warning("verify_portal_session: session_id=%s browser page was closed", session_id)
            session.status = "expired"
            await self.close_session(session_id)
            return None

        try:
            current_url = session.page.url.lower()
            if "login.aspx" in current_url:
                logger.warning("verify_portal_session: session_id=%s redirected to %s", session_id, session.page.url)
                session.status = "expired"
                await self.close_session(session_id)
                return None
            session.last_verified_at = now
            session.expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
            return session
        except Exception as exc:
            logger.warning("Failed to verify portal session %s: %s", session_id, exc)
            session.status = "expired"
            await self.close_session(session_id)
            return None

    async def close_session(self, session_id: str) -> None:
        """Terminate an authenticated session and release its browser context."""
        async with self._lock:
            session = self._sessions.pop(session_id, None)
        self._delete_session_state(session_id)
        if session is not None:
            session.status = "logged_out"
            await browser_manager.close_context(session.context)

    async def cleanup_expired(self) -> None:
        """Close expired challenges and idle/expired sessions."""
        now = datetime.now(timezone.utc)
        expired_challenges = []
        expired_sessions = []
        async with self._lock:
            for cid, ch in list(self._challenges.items()):
                if now >= ch.expires_at or ch.page.is_closed():
                    expired_challenges.append(self._challenges.pop(cid))
            for sid, sess in list(self._sessions.items()):
                if now >= sess.expires_at or sess.page.is_closed():
                    expired_sessions.append(self._sessions.pop(sid))

        for ch in expired_challenges:
            await browser_manager.close_context(ch.context)
        for sess in expired_sessions:
            await browser_manager.close_context(sess.context)

    async def keepalive_active_sessions(self) -> None:
        """Ping the NIC portal via context.request to prolong server-side sessions without disturbing pages."""
        async with self._lock:
            active_sessions = list(self._sessions.values())

        for sess in active_sessions:
            if sess.page.is_closed():
                continue
            try:
                resp = await sess.context.request.get(
                    "https://ewaybillgst.gov.in/mainmenu.aspx",
                    timeout=15000,
                )
                if "login.aspx" in resp.url.lower():
                    logger.info("Keepalive detected NIC portal logout for session_id=%s", sess.session_id)
                    sess.status = "expired"
                    await self.close_session(sess.session_id)
                    continue

                now = datetime.now(timezone.utc)
                sess.last_verified_at = now
                sess.expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
                await self._save_session_state(sess.session_id, sess.context)
                logger.debug("Portal keepalive refreshed session_id=%s", sess.session_id)
            except Exception as exc:
                logger.debug("Portal keepalive failed for session_id=%s: %s", sess.session_id, exc)

    def start_keepalive_loop(self) -> None:
        """Start background keepalive loop for active Playwright portal sessions."""
        if self._keepalive_task is not None and not self._keepalive_task.done():
            return

        async def _loop() -> None:
            interval = max(60, int(settings.PORTAL_KEEPALIVE_INTERVAL_SECONDS))
            while True:
                await asyncio.sleep(interval)
                await self.keepalive_active_sessions()

        self._keepalive_task = asyncio.create_task(_loop())

    async def stop_keepalive_loop(self) -> None:
        """Stop background keepalive loop cleanly."""
        if self._keepalive_task is not None:
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
            self._keepalive_task = None

    async def shutdown_all(self) -> None:
        """Close all challenges and active sessions on application shutdown."""
        await self.stop_keepalive_loop()
        async with self._lock:
            challenges = list(self._challenges.values())
            sessions = list(self._sessions.values())
            self._challenges.clear()
            self._sessions.clear()
        for ch in challenges:
            await browser_manager.close_context(ch.context)
        for sess in sessions:
            await browser_manager.close_context(sess.context)


session_manager = SessionManager()
