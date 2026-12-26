import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)


class GeoWarriorAPIError(RuntimeError):
    """Raised when GeoWarrior returns unusable data."""


@dataclass
class CacheEntry:
    payload: dict[str, Any]
    saved_at: float


class GeoWarriorClient:
    """One reusable HTTP session + TTL cache + stale-if-error fallback."""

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

        # The public bot contract is intentionally strict: unexpected payloads
        # should fail visibly rather than silently show empty data.
        for key in ("events", "bouts"):
            if key in payload and not isinstance(payload[key], list):
                raise GeoWarriorAPIError(f"API field '{key}' must be a list")

        payload.setdefault("events", [])
        payload.setdefault("bouts", [])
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
                        raise aiohttp.ClientResponseError(
                            request_info=response.request_info,
                            history=response.history,
                            status=response.status,
                            message="Temporary GeoWarrior API error",
                            headers=response.headers,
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

            except GeoWarriorAPIError:
                raise
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                last_error = exc
                if attempt < 2:
                    await asyncio.sleep(0.4 * (2 ** attempt))

        raise GeoWarriorAPIError(
            f"Could not reach GeoWarrior API: {last_error}"
        ) from last_error

    async def get_data(
        self, force_refresh: bool = False
    ) -> tuple[dict[str, Any], str, int]:
        now = time.monotonic()
        entry = self.cache
        if (
            not force_refresh
            and entry
            and now - entry.saved_at <= self.cache_ttl
        ):
            return entry.payload, "cached", int(now - entry.saved_at)

        async with self.lock:
            now = time.monotonic()
            entry = self.cache

            # Another request may have refreshed while this request waited.
            if (
                not force_refresh
                and entry
                and now - entry.saved_at <= self.cache_ttl
            ):
                return entry.payload, "cached", int(now - entry.saved_at)

            try:
                payload = await self._request()
                self.cache = CacheEntry(payload=payload, saved_at=time.monotonic())
                return payload, "fresh", 0
            except Exception:
                logger.exception("GeoWarrior API refresh failed")
                entry = self.cache
                if entry:
                    age = int(time.monotonic() - entry.saved_at)
                    if age <= self.stale_ttl:
                        logger.warning("Serving stale GeoWarrior cache (%ss old)", age)
                        return entry.payload, "stale", age
                raise
