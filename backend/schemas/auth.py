from typing import Optional

from pydantic import BaseModel, Field


class AuthInitResponse(BaseModel):
    challenge_id: str
    captcha_image: str


class CaptchaRefreshRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8, max_length=128)


class CaptchaRefreshResponse(BaseModel):
    challenge_id: str
    captcha_image: str


class LoginRequest(BaseModel):
    challenge_id: str = Field(..., min_length=8, max_length=128)
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=3, max_length=200)
    captcha: str = Field(..., min_length=1, max_length=20)


class AccountInfo(BaseModel):
    username: str
    gstin: Optional[str] = None
    display_name: Optional[str] = None


class AuthSessionResponse(BaseModel):
    authenticated: bool
    account: Optional[AccountInfo] = None
    session_status: str
    message: Optional[str] = None

