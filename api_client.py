import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

FAILURE_COOLDOWN_SECONDS = 15
MIN_FORCE_INTERVAL_SECONDS = 5


class GeoWarriorAPIError(RuntimeError):
    """Raised when GeoWarrior returns an invalid or unusable response."""


class GeoWarriorTemporaryError(GeoWarriorAPIError):
    """Raised for temporary network, rate-limit, or upstream-server failures."""


@dataclass
class CacheEntry:
    payload: dict[str, Any]
    saved_at: float


class GeoWarriorClient:
    """Reusable HTTP session with TTL cache and transient-error fallback."""

    def __init__(
        self,
        base_url: str,
        token: str,
        cache_ttl: int = 45,
        stale_ttl: int = 600,
        timeout_seconds: int = 12,
    ) -> None:
        self.url = f"{base_url.rstrip('/')}/api/mma/bot"
        self.headers = {"Authorization": f"Bearer {token}"}
        self.cache_ttl = cache_ttl
        self.stale_ttl = stale_ttl
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        self.session: aiohttp.ClientSession | None = None
        self.cache: CacheEntry | None = None
        self.lock = asyncio.Lock()
        self.failed_at: float | None = None

    async def start(self) -> None:
        if self.session is None or self.session.closed:
            connector = aiohttp.TCPConnector(
                limit=20,
                ttl_dns_cache=300,
                enable_cleanup_closed=True,
            )
            self.session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers=self.headers,
                connector=connector,
                raise_for_status=False,
            )

    async def close(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()

    @staticmethod
    def _validate(payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise GeoWarriorAPIError("API response must be a JSON object")

        # Both arrays are required by the documented /api/mma/bot contract.
        for key in ("events", "bouts"):
            if key not in payload:
                raise GeoWarriorAPIError(f"API response is missing '{key}'")
            if not isinstance(payload[key], list):
                raise GeoWarriorAPIError(f"API field '{key}' must be a list")

        return payload

    async def _request(self) -> dict[str, Any]:
        if self.session is None or self.session.closed:
            await self.start()

        assert self.session is not None
        last_error: Exception | None = None

        for attempt in range(3):
            try:
                async with self.session.get(self.url) as response:
                    if response.status in (401, 403):
                        raise GeoWarriorAPIError(
                            f"API authentication failed (HTTP {response.status})"
                        )

                    if response.status == 429 or response.status >= 500:
                        raise GeoWarriorTemporaryError(
                            f"Temporary GeoWarrior API error (HTTP {response.status})"
                        )

                    if response.status != 200:
                        body = (await response.text())[:300]
                        raise GeoWarriorAPIError(
                            f"GeoWarrior API returned HTTP {response.status}: {body}"
                        )

                    try:
                        payload = await response.json()
                    except (aiohttp.ContentTypeError, ValueError) as exc:
                        raise GeoWarriorAPIError(
                            "GeoWarrior API did not return valid JSON"
                        ) from exc

                    return self._validate(payload)

            except GeoWarriorTemporaryError as exc:
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(0.4 * (2 ** attempt))
            except GeoWarriorAPIError:
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(0.4 * (2 ** attempt))

        raise GeoWarriorTemporaryError(
            f"Could not reach GeoWarrior API: {last_error}"
        ) from last_error

    def _stale_or_raise(
        self, error: GeoWarriorTemporaryError
    ) -> tuple[dict[str, Any], str, int]:
        entry = self.cache
        if entry:
            age = int(time.monotonic() - entry.saved_at)
            if age <= self.stale_ttl:
                logger.warning("Serving stale GeoWarrior cache (%ss old)", age)
                return entry.payload, "stale", age
        raise error

    async def get_data(
        self, force_refresh: bool = False
    ) -> tuple[dict[str, Any], str, int]:
        async with self.lock:
            now = time.monotonic()
            entry = self.cache
            min_age = MIN_FORCE_INTERVAL_SECONDS if force_refresh else self.cache_ttl

            if (
                self.failed_at is not None
                and now - self.failed_at < FAILURE_COOLDOWN_SECONDS
            ):
                return self._stale_or_raise(
                    GeoWarriorTemporaryError("GeoWarrior API is temporarily unavailable")
                )

            if entry and now - entry.saved_at <= min_age:
                return entry.payload, "cached", int(now - entry.saved_at)

            try:
                payload = await self._request()
            except GeoWarriorTemporaryError as exc:
                logger.warning("GeoWarrior API refresh failed: %s", exc)
                self.failed_at = time.monotonic()
                return self._stale_or_raise(exc)
            # Authentication, HTTP 4xx (except 429), invalid JSON, and schema
            # errors are permanent/configuration errors: never hide them with
            # stale data and never place them in the outage cooldown.
            except GeoWarriorAPIError:
                raise

            self.failed_at = None
            self.cache = CacheEntry(payload=payload, saved_at=time.monotonic())
            return payload, "fresh", 0
