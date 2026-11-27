import base64
from dataclasses import dataclass
import logging
from typing import Optional

from fastapi import status
from playwright.async_api import Dialog, Page

from core.config import settings
from core.exceptions import AppException
from services.ewaybill.browser import browser_manager
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)


@dataclass
class LoginResult:
    """Structured outcome of a portal login attempt."""

    success: bool
    status_code_name: str  # "success" | "invalid_captcha" | "invalid_credentials" | "verification_required" | "portal_error"
    message: str
    session: Optional[AuthenticatedSession] = None
    captcha_image: Optional[str] = None


class LoginService:
    """Handles E-Way Bill portal navigation, CAPTCHA capture, and credential submission."""

    async def _capture_captcha_data_url(self, page: Page) -> str:
        """Capture the rendered #imgcaptcha element from the active browser session."""
        captcha_locator = page.locator("#imgcaptcha")
        await captcha_locator.wait_for(state="visible", timeout=15000)
        png_bytes = await captcha_locator.screenshot(type="png")
        encoded = base64.b64encode(png_bytes).decode("ascii")
        return f"data:image/png;base64,{encoded}"

    async def _dismiss_initial_popups(self, page: Page) -> None:
        """Close any informational modal dialogs on the login page if present."""
        for selector in ("button.close", ".modal .btn-close", "#btnClose"):
            try:
                loc = page.locator(selector).first
                if await loc.is_visible(timeout=500):
                    await loc.click()
            except Exception:
                pass

    async def init_login(self) -> tuple[str, str, str]:
        """Open the official E-Way Bill login page in an isolated context and fetch CAPTCHA."""
        context = await browser_manager.create_isolated_context()
        try:
            page = await context.new_page()
            await page.goto(
                settings.EWAYBILL_LOGIN_URL,
                wait_until="domcontentloaded",
                timeout=30000,
            )
            await self._dismiss_initial_popups(page)
            captcha_image = await self._capture_captcha_data_url(page)
            challenge = await session_manager.register_challenge(context=context, page=page)
            logger.info("Initialized portal login challenge_id=%s", challenge.challenge_id)
            return challenge.challenge_id, challenge.challenge_secret, captcha_image
        except Exception as exc:
            await browser_manager.close_context(context)
            logger.error("Failed to initialize E-Way Bill login page: %s", exc)
            raise AppException(
                message="Unable to reach the E-Way Bill portal login page. Please try again.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="PORTAL_UNREACHABLE",
            ) from exc

    async def refresh_captcha(self, challenge_id: str, challenge_secret: str) -> str:
        """Reload the login page in the same isolated context to fetch a fresh CAPTCHA."""
        challenge = await session_manager.get_challenge(challenge_id, challenge_secret)
        if challenge is None:
            raise AppException(
                message="Login session expired. Please refresh the page to start a new CAPTCHA.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="CHALLENGE_EXPIRED",
            )

        try:
            await challenge.page.reload(wait_until="domcontentloaded", timeout=30000)
            await self._dismiss_initial_popups(challenge.page)
            return await self._capture_captcha_data_url(challenge.page)
        except Exception as exc:
            logger.error("Failed to refresh CAPTCHA for challenge_id=%s: %s", challenge_id, exc)
            raise AppException(
                message="Failed to refresh CAPTCHA from the E-Way Bill portal.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="CAPTCHA_REFRESH_FAILED",
            ) from exc

    async def _extract_portal_error(self, page: Page, dialog_messages: list[str]) -> str:
        """Extract visible error text from JS alerts or portal validation labels."""
        if dialog_messages:
            return dialog_messages[-1].strip()

        selectors = [
            "#lbl_error",
            "#lblMessage",
            "#lblError",
            "#ValidationSummary1",
            ".alert-danger",
            ".text-danger",
            "span[style*='Red']",
            "span[style*='red']",
        ]
        for selector in selectors:
            try:
                loc = page.locator(selector).first
                if await loc.is_visible(timeout=400):
                    text = (await loc.inner_text()).strip()
                    if text:
                        return text
            except Exception:
                continue
        return "Authentication failed on the E-Way Bill portal."

    def _classify_error(self, error_text: str) -> str:
        lower = error_text.lower()
        if "captcha" in lower or "security code" in lower:
            return "invalid_captcha"
        if any(tok in lower for tok in ("otp", "verification", "2fa", "two factor", "authenticate")):
            return "verification_required"
        if any(
            tok in lower
            for tok in (
                "invalid login",
                "invalid username",
                "invalid password",
                "user name",
                "password",
                "locked",
                "blocked",
            )
        ):
            return "invalid_credentials"
        return "portal_error"

    async def submit_login(
        self,
        challenge_id: str,
        challenge_secret: str,
        username: str,
        password: str,
        captcha: str,
    ) -> LoginResult:
        """Submit portal credentials and manual CAPTCHA through the active browser session."""
        challenge = await session_manager.get_challenge(challenge_id, challenge_secret)
        if challenge is None:
            raise AppException(
                message="Login challenge expired or invalid. Please refresh the CAPTCHA and try again.",
                status_code=status.HTTP_400_BAD_REQUEST,
                code="CHALLENGE_EXPIRED",
            )

        page = challenge.page
        dialog_messages: list[str] = []

        async def handle_dialog(dialog: Dialog) -> None:
            dialog_messages.append(dialog.message)
            try:
                await dialog.dismiss()
            except Exception:
                pass

        page.on("dialog", handle_dialog)
        try:
            await page.locator("#txt_username").fill(username)
            await page.locator("#txt_password").fill(password)
            await page.locator("#txtCaptcha").fill(captcha.upper())

            logger.info("Submitting portal login for username='%s'", username)
            try:
                async with page.expect_navigation(wait_until="domcontentloaded", timeout=20000):
                    await page.locator("#btnLogin").click()
            except Exception:
                await page.wait_for_load_state("domcontentloaded", timeout=10000)

            current_url = page.url.lower()
            if "login.aspx" not in current_url:
                page_text = (await page.locator("body").inner_text()).lower()
                if any(tok in current_url for tok in ("mandatory2fa", "otp", "verify")) or "enter otp" in page_text:
                    await session_manager.discard_challenge(challenge_id)
                    logger.warning("Portal requires Mandatory 2FA/OTP for username='%s' url=%s", username, page.url)
                    return LoginResult(
                        success=False,
                        status_code_name="verification_required",
                        message="Additional portal verification (Mandatory 2FA / OTP) is required.",
                    )

                gstin = None
                display_name = username
                try:
                    header_text = await page.locator("body").inner_text()
                    for line in header_text.splitlines():
                        if "Name :" in line and ("GSTIN" in line or "TRANSIN" in line):
                            parts = line.split("Name :", 1)
                            if ":" in parts[0]:
                                gstin = parts[0].split(":")[-1].replace("-", "").strip()
                            display_name = parts[1].split("-")[0].strip() or username
                            break
                except Exception:
                    pass

                session = await session_manager.promote_to_session(
                    challenge=challenge,
                    username=username,
                    gstin=gstin,
                    display_name=display_name,
                )
                logger.info("Portal login succeeded for username='%s' session_id=%s", username, session.session_id)
                return LoginResult(
                    success=True,
                    status_code_name="success",
                    message="Authenticated with the E-Way Bill portal.",
                    session=session,
                )

            error_text = await self._extract_portal_error(page, dialog_messages)
            category = self._classify_error(error_text)
            fresh_captcha = None
            try:
                fresh_captcha = await self._capture_captcha_data_url(page)
            except Exception:
                pass

            logger.warning(
                "Portal login failed for username='%s' category=%s portal_message=%r",
                username,
                category,
                error_text,
            )
            return LoginResult(
                success=False,
                status_code_name=category,
                message=error_text,
                captcha_image=fresh_captcha,
            )
        except Exception as exc:
            logger.error("Unexpected error during portal login for username='%s': %s", username, exc)
            raise AppException(
                message="Error communicating with the E-Way Bill portal during login.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="PORTAL_LOGIN_ERROR",
            ) from exc
        finally:
            try:
                page.remove_listener("dialog", handle_dialog)
            except Exception:
                pass


login_service = LoginService()
