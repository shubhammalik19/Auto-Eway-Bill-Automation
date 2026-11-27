from datetime import datetime, timezone
import json
import logging
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Response, status
from fastapi.responses import JSONResponse
import jwt
from sqlalchemy import select

from core.config import settings
from core.database import AsyncSessionLocal
from core.exceptions import AppException
from core.rate_limit import enforce_auth_rate_limit
from core.security import create_access_token, decode_access_token
from models.account import GstAccount
from models.session import PortalSession
from schemas.auth import (
    AccountInfo,
    AuthInitResponse,
    AuthSessionResponse,
    CaptchaRefreshRequest,
    CaptchaRefreshResponse,
    LoginRequest,
)
from services.ewaybill.login import login_service
from services.ewaybill.session import AuthenticatedSession, session_manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])

ACCESS_COOKIE_NAME = "ewb_access_token"
CHALLENGE_COOKIE_NAME = "ewb_challenge"


def _set_challenge_cookie(response: Response, challenge_secret: str) -> None:
    response.set_cookie(
        key=CHALLENGE_COOKIE_NAME,
        value=challenge_secret,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        max_age=600,
        path="/api/auth",
    )


def _set_access_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )


async def _persist_login_metadata(session: AuthenticatedSession) -> None:
    """Persist GST account and active session metadata in MySQL if available."""
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(GstAccount).where(GstAccount.username == session.username)
            )
            account = result.scalar_one_or_none()
            now = datetime.now(timezone.utc)
            if account is None:
                account = GstAccount(
                    username=session.username,
                    gstin=session.gstin,
                    display_name=session.display_name,
                    is_active=True,
                    last_login_at=now,
                )
                db.add(account)
                await db.flush()
            else:
                account.last_login_at = now
                if session.gstin:
                    account.gstin = session.gstin
                if session.display_name:
                    account.display_name = session.display_name

            portal_session = PortalSession(
                account_id=account.id,
                session_id=session.session_id,
                status="active",
                expires_at=session.expires_at,
                last_verified_at=now,
            )
            db.add(portal_session)
            await db.commit()
    except Exception as exc:
        logger.warning("Could not persist login metadata to MySQL: %s", exc)


async def _mark_session_closed_in_db(session_id: str, new_status: str = "logged_out") -> None:
    """Update PortalSession status in MySQL if available."""
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(PortalSession).where(PortalSession.session_id == session_id)
            )
            portal_session = result.scalar_one_or_none()
            if portal_session is not None:
                portal_session.status = new_status
                await db.commit()
    except Exception as exc:
        logger.warning("Could not update session status in MySQL: %s", exc)


async def get_current_session(
    ewb_access_token: Optional[str] = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
) -> AuthenticatedSession:
    """Dependency for protected endpoints requiring an active portal session."""
    if not ewb_access_token:
        raise AppException(
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHENTICATED",
        )
    try:
        payload = decode_access_token(ewb_access_token)
        session_id = payload.get("sid")
        username = payload.get("sub")
    except jwt.PyJWTError as exc:
        raise AppException(
            message="Invalid or expired authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
        ) from exc

    if not session_id:
        raise AppException(
            message="Invalid session token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="INVALID_TOKEN",
        )

    session = await session_manager.verify_portal_session(session_id, username=username)
    if session is None:
        await _mark_session_closed_in_db(session_id, "expired")
        raise AppException(
            message="Your E-Way Bill portal session has expired. Please log in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="SESSION_EXPIRED",
        )
    return session


@router.get(
    "/dev-defaults",
    summary="Load optional local development login defaults from storage/user.json",
)
async def get_dev_defaults() -> dict:
    """Return local test credentials only in development+debug mode when storage/user.json exists."""
    if not (settings.DEBUG and settings.APP_ENV == "development"):
        return {"user_name": "", "password": ""}

    user_file = settings.storage_dir / "user.json"
    if not user_file.exists():
        return {"user_name": "", "password": ""}

    try:
        data = json.loads(user_file.read_text(encoding="utf-8"))
        return {
            "user_name": str(data.get("user_name", "")),
            "password": str(data.get("password", "")),
        }
    except Exception:
        return {"user_name": "", "password": ""}


@router.post(
    "/init",
    response_model=AuthInitResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Initialize E-Way Bill portal login session and fetch CAPTCHA",
)
async def init_auth(response: Response) -> AuthInitResponse:
    challenge_id, challenge_secret, captcha_image = await login_service.init_login()
    _set_challenge_cookie(response, challenge_secret)
    return AuthInitResponse(challenge_id=challenge_id, captcha_image=captcha_image)


@router.post(
    "/captcha/refresh",
    response_model=CaptchaRefreshResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Refresh CAPTCHA image in the active browser session",
)
async def refresh_captcha(
    payload: CaptchaRefreshRequest,
    ewb_challenge: Optional[str] = Cookie(default=None, alias=CHALLENGE_COOKIE_NAME),
) -> CaptchaRefreshResponse:
    if not ewb_challenge:
        raise AppException(
            message="Missing login challenge cookie. Please reload the login page.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CHALLENGE_COOKIE_MISSING",
        )
    captcha_image = await login_service.refresh_captcha(payload.challenge_id, ewb_challenge)
    return CaptchaRefreshResponse(challenge_id=payload.challenge_id, captcha_image=captcha_image)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
    summary="Submit GST portal credentials and manual CAPTCHA",
)
async def login(
    payload: LoginRequest,
    response: Response,
    ewb_challenge: Optional[str] = Cookie(default=None, alias=CHALLENGE_COOKIE_NAME),
) -> Response:
    if not ewb_challenge:
        raise AppException(
            message="Missing login challenge cookie. Please refresh the CAPTCHA and try again.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="CHALLENGE_COOKIE_MISSING",
        )

    result = await login_service.submit_login(
        challenge_id=payload.challenge_id,
        challenge_secret=ewb_challenge,
        username=payload.username.strip(),
        password=payload.password,
        captcha=payload.captcha.strip(),
    )

    if not result.success or result.session is None:
        http_status = (
            status.HTTP_403_FORBIDDEN
            if result.status_code_name == "verification_required"
            else status.HTTP_401_UNAUTHORIZED
        )
        return JSONResponse(
            status_code=http_status,
            content={
                "success": False,
                "error": {
                    "code": result.status_code_name.upper(),
                    "message": result.message,
                    "details": {"captcha_image": result.captcha_image},
                },
            },
        )

    await _persist_login_metadata(result.session)
    token = create_access_token(
        subject=result.session.username,
        session_id=result.session.session_id,
    )

    body = AuthSessionResponse(
        authenticated=True,
        account=AccountInfo(
            username=result.session.username,
            gstin=result.session.gstin,
            display_name=result.session.display_name,
        ),
        session_status="active",
        message=result.message,
    )
    json_response = JSONResponse(status_code=status.HTTP_200_OK, content=body.model_dump())
    _set_access_cookie(json_response, token)
    json_response.delete_cookie(key=CHALLENGE_COOKIE_NAME, path="/api/auth")
    return json_response


@router.get(
    "/session",
    response_model=AuthSessionResponse,
    summary="Verify current JWT and active E-Way Bill portal session",
)
async def get_session(
    response: Response,
    ewb_access_token: Optional[str] = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
) -> AuthSessionResponse:
    if not ewb_access_token:
        return AuthSessionResponse(authenticated=False, session_status="unauthenticated")

    try:
        payload = decode_access_token(ewb_access_token)
        session_id = payload.get("sid")
        username = payload.get("sub")
    except jwt.PyJWTError:
        response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
        return AuthSessionResponse(authenticated=False, session_status="expired")

    if not session_id:
        response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
        return AuthSessionResponse(authenticated=False, session_status="expired")

    session = await session_manager.verify_portal_session(session_id, username=username)
    if session is None:
        await _mark_session_closed_in_db(session_id, "expired")
        response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
        return AuthSessionResponse(authenticated=False, session_status="expired")

    return AuthSessionResponse(
        authenticated=True,
        account=AccountInfo(
            username=session.username,
            gstin=session.gstin,
            display_name=session.display_name,
        ),
        session_status=session.status,
    )


@router.post(
    "/logout",
    response_model=AuthSessionResponse,
    summary="Logout and close isolated Playwright browser session",
)
async def logout(
    response: Response,
    ewb_access_token: Optional[str] = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
) -> AuthSessionResponse:
    if ewb_access_token:
        try:
            payload = decode_access_token(ewb_access_token)
            session_id = payload.get("sid")
            if session_id:
                await session_manager.close_session(session_id)
                await _mark_session_closed_in_db(session_id, "logged_out")
        except jwt.PyJWTError:
            pass

    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return AuthSessionResponse(
        authenticated=False,
        session_status="logged_out",
        message="Logged out successfully.",
    )

