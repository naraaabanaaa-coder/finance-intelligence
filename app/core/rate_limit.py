"""Pembatasan laju (rate limit) dan penguncian sementara gagal masuk (Tahap 17).

Implementasi memori lokal yang aman untuk multi-utas. Untuk deployment banyak
instance, penyimpanan ini dapat diganti Redis tanpa mengubah antarmukanya.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Membatasi jumlah permintaan dalam satu jendela waktu."""

    def __init__(self, *, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, *, now: float | None = None) -> tuple[bool, int]:
        """Periksa apakah ``key`` boleh melanjutkan.

        Mengembalikan ``(diizinkan, sisa_detik_tunggu)``.
        """
        current = time.monotonic() if now is None else now
        cutoff = current - self.window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (current - bucket[0])) + 1)
                return False, retry_after

            bucket.append(current)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class LoginLockoutTracker:
    """Penguncian sementara setelah beberapa kali gagal masuk berturut-turut."""

    def __init__(
        self,
        *,
        max_failures: int = 5,
        lockout_seconds: float = 300.0,
    ) -> None:
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self._failures: dict[str, int] = defaultdict(int)
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def is_locked(self, key: str, *, now: float | None = None) -> tuple[bool, int]:
        """True jika ``key`` sedang dikunci sementara."""
        current = time.monotonic() if now is None else now
        with self._lock:
            until = self._locked_until.get(key)
            if until is None:
                return False, 0
            if current >= until:
                del self._locked_until[key]
                self._failures.pop(key, None)
                return False, 0
            return True, max(1, int(until - current) + 1)

    def record_failure(self, key: str, *, now: float | None = None) -> bool:
        """Catat satu kegagalan masuk. True jika sekarang mulai terkunci."""
        current = time.monotonic() if now is None else now
        with self._lock:
            self._failures[key] += 1
            if self._failures[key] >= self.max_failures:
                self._locked_until[key] = current + self.lockout_seconds
                return True
            return False

    def record_success(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()
            self._locked_until.clear()


__all__ = ["LoginLockoutTracker", "SlidingWindowRateLimiter"]
