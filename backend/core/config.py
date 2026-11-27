from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "EWayBill-AutoExtend"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Database (MySQL)
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = "12345"
    DB_NAME: str = "ewaybill_db"
    DB_UNIX_SOCKET: str = ""
    DATABASE_URL: str = ""

    # Security & JWT
    SECRET_KEY: str = "change-this-to-a-secure-random-secret-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 43200  # 30 days
    PORTAL_KEEPALIVE_INTERVAL_SECONDS: int = 600  # 10 minutes
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # Rate Limiting
    AUTH_RATE_LIMIT_MAX_REQUESTS: int = 20
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Playwright / Browser Automation
    EWAYBILL_LOGIN_URL: str = "https://ewaybillgst.gov.in/Login.aspx"
    PLAYWRIGHT_HEADLESS: bool = False
    BROWSER_STORAGE_DIR: str = "storage/sessions"
    SESSION_IDLE_TIMEOUT_MINUTES: int = 30
    LOG_LEVEL: str = "INFO"

    @property
    def logs_dir(self) -> Path:
        path = BASE_DIR / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def storage_dir(self) -> Path:
        path = BASE_DIR / "storage"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def browser_sessions_dir(self) -> Path:
        path = BASE_DIR / self.BROWSER_STORAGE_DIR
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _build_mysql_url(self, driver: str) -> str:
        if self.DATABASE_URL:
            if driver == "pymysql" and "+aiomysql" in self.DATABASE_URL:
                return self.DATABASE_URL.replace("+aiomysql", "+pymysql", 1)
            if driver == "aiomysql" and "+pymysql" in self.DATABASE_URL:
                return self.DATABASE_URL.replace("+pymysql", "+aiomysql", 1)
            return self.DATABASE_URL

        user = quote_plus(self.DB_USER)
        password = quote_plus(self.DB_PASSWORD)
        auth = f"{user}:{password}" if self.DB_PASSWORD else user
        base = f"mysql+{driver}://{auth}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        if self.DB_UNIX_SOCKET:
            return f"{base}&unix_socket={quote_plus(self.DB_UNIX_SOCKET)}"
        return base

    @property
    def async_database_url(self) -> str:
        return self._build_mysql_url("aiomysql")

    @property
    def sync_database_url(self) -> str:
        return self._build_mysql_url("pymysql")


settings = Settings()

