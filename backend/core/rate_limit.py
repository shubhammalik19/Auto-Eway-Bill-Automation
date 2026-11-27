from collections import defaultdict, deque
import time
from typing import Deque, Dict

from fastapi import Request, status

from core.config import settings
from core.exceptions import AppException


class SlidingWindowRateLimiter:
    """In-memory sliding-window rate limiter keyed by client IP and route."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]

        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_requests:
            raise AppException(
                message="Too many authentication attempts. Please wait a moment and try again.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="RATE_LIMIT_EXCEEDED",
            )

        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


auth_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.AUTH_RATE_LIMIT_MAX_REQUESTS,
    window_seconds=settings.AUTH_RATE_LIMIT_WINDOW_SECONDS,
)


async def enforce_auth_rate_limit(request: Request) -> None:
    """FastAPI dependency to rate-limit authentication endpoints."""
    client_host = request.client.host if request.client else "unknown"
    key = f"{client_host}:{request.url.path}"
    auth_rate_limiter.check(key)

