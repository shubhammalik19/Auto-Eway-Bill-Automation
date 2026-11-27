# Task 2: GST Portal Login & Session Management

## Overview

Implements end-to-end authentication against the official GST E-Way Bill portal (`https://ewaybillgst.gov.in/Login.aspx`) using **Async Playwright (Chromium)**, manual CAPTCHA verification, isolated browser contexts per session, and internal JWTs stored in HttpOnly cookies.

## Architecture & Flow

1. **Initialize Login (`POST /api/auth/init`)**
   - Creates a fresh isolated Playwright `BrowserContext` and navigates to `https://ewaybillgst.gov.in/Login.aspx`.
   - Captures the `#imgcaptcha` element screenshot directly from the active browser session as a base64 PNG data URL.
   - Registers a short-lived challenge (`challenge_id`) bound to an HttpOnly `ewb_challenge` cookie to prevent cross-session challenge access.

2. **Refresh CAPTCHA (`POST /api/auth/captcha/refresh`)**
   - Validates `challenge_id` against the `ewb_challenge` cookie.
   - Reloads `Login.aspx` in the same browser context (refreshing both `#imgcaptcha` and portal CSRF/`__VIEWSTATE` tokens) and returns the new CAPTCHA image.

3. **Submit Portal Login (`POST /api/auth/login`)**
   - Validates `challenge_id` + `ewb_challenge` cookie.
   - Fills `#txt_username`, `#txt_password`, and `#txtCaptcha`, then clicks `#btnLogin` in the active Playwright page.
   - Detects portal outcomes:
     - **Success**: Redirect away from `Login.aspx` (without OTP/verification gate). Promotes the isolated `BrowserContext` to an active `AuthenticatedSession`, persists `GstAccount` and `PortalSession` metadata in MySQL (when available), and issues an internal HS256 JWT in an HttpOnly `ewb_access_token` cookie.
     - **Invalid CAPTCHA / Invalid Credentials / Portal Error**: Returns `401` with the portal's error message and a refreshed CAPTCHA image; **never** issues a JWT.
     - **Additional Verification (OTP/2FA)**: Returns `403` and discards the challenge.

4. **Session Verification (`GET /api/auth/session`)**
   - Validates the HttpOnly `ewb_access_token` JWT and checks that the underlying Playwright page/context is still open and has not been redirected back to `Login.aspx`.
   - Automatically marks expired sessions and cleans up browser resources.

5. **Logout (`POST /api/auth/logout`)**
   - Closes the user's isolated Playwright `BrowserContext`, marks `PortalSession.status = "logged_out"` in MySQL, and clears the `ewb_access_token` cookie.

## Database Schema

Alembic migration `backend/migrations/versions/20261127_0001_create_auth_tables.py` adds:
- `gst_accounts`: `id`, `username` (unique), `gstin`, `display_name`, `is_active`, `last_login_at`, `created_at`, `updated_at` (never stores plaintext passwords).
- `portal_sessions`: `id`, `account_id` (FK -> `gst_accounts.id`), `session_id` (unique), `status`, `expires_at`, `last_verified_at`, `created_at`, `updated_at`.

## Security Controls

- **Manual CAPTCHA only**: No CAPTCHA bypass or automated solving.
- **HttpOnly Cookies**: Both `ewb_access_token` (JWT) and `ewb_challenge` (challenge secret) are stored in HttpOnly cookies.
- **No Frontend Secret Persistence**: GST passwords, CAPTCHA answers, and portal cookies are never stored in `localStorage` or `sessionStorage`.
- **Rate Limiting**: `backend/core/rate_limit.py` applies a sliding-window rate limit (`AUTH_RATE_LIMIT_MAX_REQUESTS` / `AUTH_RATE_LIMIT_WINDOW_SECONDS`) to `/api/auth/init`, `/api/auth/captcha/refresh`, and `/api/auth/login`.
- **Log Hygiene**: Passwords, CAPTCHA inputs, cookies, and JWTs are never logged.

## Frontend Implementation

- **Login Page** (`frontend/src/pages/LoginPage.vue`): Split-screen responsive layout (dark navy `#111827` branding panel + white login form with `#4f46e5` indigo primary button, password visibility toggle, CAPTCHA image + refresh button, loading state, and error display) rendered without dashboard sidebar/header.
- **Pinia Store** (`frontend/src/stores/authStore.js`): Manages `isAuthenticated`, `account`, `challengeId`, `captchaImage`, `sessionStatus`, `loading`, `captchaLoading`, `error`, and `initialized`.
- **Router Guards** (`frontend/src/router/index.js`) & **401 Interceptor** (`frontend/src/services/api.js`):
  - Verifies session on initial load / page refresh.
  - Redirects unauthenticated users to `/login` and authenticated users away from `/login` to `/dashboard`.
  - Redirects to `/login` without full-page reload if the portal session expires.

## Verification

- Backend unit tests (`backend/tests/test_auth.py` and `backend/tests/test_health.py`): `uv run pytest -v` (8 passed).
- Frontend production build: `npm run build` in `frontend/` succeeded.
- Live portal check against `https://ewaybillgst.gov.in/Login.aspx`: verified `POST /api/auth/init`, `POST /api/auth/captcha/refresh`, and `POST /api/auth/login` rejection (`401 INVALID_CAPTCHA` with no JWT issued).

