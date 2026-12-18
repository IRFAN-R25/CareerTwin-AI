"""Lightweight in-memory sliding-window rate limiter for API & auth protection."""

import hashlib
import threading
import time
from collections import defaultdict, deque

from fastapi import Request, status

from app.core.exceptions import AppError


class SlidingWindowRateLimiter:
    """Thread-safe per-client sliding-window request limiter."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Record a request hit and raise AppError(429) if limit is exceeded."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                raise AppError(
                    message="Too many requests. Please slow down and try again shortly.",
                    code="RATE_LIMIT_EXCEEDED",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            bucket.append(now)

    def reset(self) -> None:
        """Clear recorded request counters (primarily for tests)."""
        with self._lock:
            self._hits.clear()


def extract_rate_limit_key(request: Request, *, scope: str = "api") -> str:
    """Resolve non-PII rate-limit key without exposing raw tokens or trusting spoofed IDs."""
    host = request.client.host if request.client else "unknown"
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header:
        digest = hashlib.sha256(auth_header.encode("utf-8")).hexdigest()[:12]
        return f"{scope}:{host}:auth:{digest}"
    client_id = request.headers.get("X-Client-ID", "").strip()
    if client_id:
        return f"{scope}:{host}:cid:{client_id[:36]}"
    return f"{scope}:{host}"
