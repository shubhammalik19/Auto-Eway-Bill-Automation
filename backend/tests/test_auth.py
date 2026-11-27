from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from core.rate_limit import auth_rate_limiter
from main import app
from services.ewaybill.login import LoginResult


def setup_function() -> None:
    auth_rate_limiter.reset()


def test_auth_init_sets_challenge_cookie() -> None:
    with patch(
        "routers.auth.login_service.init_login",
        new=AsyncMock(return_value=("chal-12345678", "secret-xyz", "data:image/png;base64,abc")),
    ):
        with TestClient(app) as client:
            resp = client.post("/api/auth/init")
            assert resp.status_code == 200
            data = resp.json()
            assert data["challenge_id"] == "chal-12345678"
            assert data["captcha_image"].startswith("data:image/png;base64,")
            assert "ewb_challenge" in resp.cookies


def test_captcha_refresh_requires_challenge_cookie() -> None:
    with TestClient(app) as client:
        resp = client.post("/api/auth/captcha/refresh", json={"challenge_id": "chal-12345678"})
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "CHALLENGE_COOKIE_MISSING"


def test_login_failure_does_not_issue_jwt_cookie() -> None:
    failed_result = LoginResult(
        success=False,
        status_code_name="invalid_captcha",
        message="Invalid Captcha",
        captcha_image="data:image/png;base64,newcap",
    )
    with patch("routers.auth.login_service.submit_login", new=AsyncMock(return_value=failed_result)):
        with TestClient(app) as client:
            client.cookies.set("ewb_challenge", "secret-xyz")
            resp = client.post(
                "/api/auth/login",
                json={
                    "challenge_id": "chal-12345678",
                    "username": "gstuser",
                    "password": "wrongpassword",
                    "captcha": "1234",
                },
            )
            assert resp.status_code == 401
            assert "ewb_access_token" not in resp.cookies
            assert resp.json()["error"]["code"] == "INVALID_CAPTCHA"
            assert resp.json()["error"]["details"]["captcha_image"] == "data:image/png;base64,newcap"


def test_login_success_issues_httponly_jwt_and_session_works() -> None:
    fake_session = SimpleNamespace(
        session_id="sess-999",
        username="gstuser",
        gstin=None,
        display_name="gstuser",
        status="active",
        expires_at=None,
    )
    success_result = LoginResult(
        success=True,
        status_code_name="success",
        message="Authenticated with the E-Way Bill portal.",
        session=fake_session,
    )
    with (
        patch("routers.auth.login_service.submit_login", new=AsyncMock(return_value=success_result)),
        patch("routers.auth._persist_login_metadata", new=AsyncMock()),
        patch(
            "routers.auth.session_manager.verify_portal_session",
            new=AsyncMock(return_value=fake_session),
        ),
        patch("routers.auth.session_manager.close_session", new=AsyncMock()),
        patch("routers.auth._mark_session_closed_in_db", new=AsyncMock()),
    ):
        with TestClient(app) as client:
            client.cookies.set("ewb_challenge", "secret-xyz")
            login_resp = client.post(
                "/api/auth/login",
                json={
                    "challenge_id": "chal-12345678",
                    "username": "gstuser",
                    "password": "secret",
                    "captcha": "ABCD",
                },
            )
            assert login_resp.status_code == 200
            assert login_resp.json()["authenticated"] is True
            assert "ewb_access_token" in login_resp.cookies

            sess_resp = client.get("/api/auth/session")
            assert sess_resp.status_code == 200
            assert sess_resp.json()["authenticated"] is True
            assert sess_resp.json()["account"]["username"] == "gstuser"

            logout_resp = client.post("/api/auth/logout")
            assert logout_resp.status_code == 200
            assert logout_resp.json()["authenticated"] is False


def test_session_unauthenticated_without_cookie() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/auth/session")
        assert resp.status_code == 200
        assert resp.json()["authenticated"] is False
        assert resp.json()["session_status"] == "unauthenticated"

