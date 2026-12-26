import time
import unittest
from unittest.mock import AsyncMock

from api_client import (
    CacheEntry,
    GeoWarriorAPIError,
    GeoWarriorClient,
    GeoWarriorTemporaryError,
)


def client() -> GeoWarriorClient:
    return GeoWarriorClient("https://example.com", "token")


class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_second_call_is_cached(self):
        api = client()
        api._request = AsyncMock(return_value={"events": [], "bouts": []})
        self.assertEqual((await api.get_data())[1], "fresh")
        self.assertEqual((await api.get_data(force_refresh=True))[1], "cached")
        self.assertEqual(api._request.await_count, 1)

    async def test_temporary_outage_serves_stale_and_cools_down(self):
        api = client()
        api.cache = CacheEntry(
            {"events": [], "bouts": []}, saved_at=time.monotonic() - 60
        )
        api._request = AsyncMock(side_effect=GeoWarriorTemporaryError("upstream down"))
        self.assertEqual((await api.get_data())[1], "stale")
        self.assertEqual((await api.get_data())[1], "stale")
        self.assertEqual(api._request.await_count, 1)

    async def test_temporary_outage_without_cache_raises_and_cools_down(self):
        api = client()
        api._request = AsyncMock(side_effect=GeoWarriorTemporaryError("upstream down"))
        for _ in range(2):
            with self.assertRaises(GeoWarriorTemporaryError):
                await api.get_data()
        self.assertEqual(api._request.await_count, 1)

    async def test_auth_or_permanent_error_never_uses_stale_cache(self):
        api = client()
        api.cache = CacheEntry(
            {"events": [], "bouts": []}, saved_at=time.monotonic() - 60
        )
        api._request = AsyncMock(side_effect=GeoWarriorAPIError("HTTP 401"))
        with self.assertRaises(GeoWarriorAPIError):
            await api.get_data()
        self.assertIsNone(api.failed_at)

    def test_unrelated_json_is_rejected(self):
        with self.assertRaises(GeoWarriorAPIError):
            GeoWarriorClient._validate({"error": "oops"})

    def test_missing_events_or_bouts_is_rejected(self):
        with self.assertRaises(GeoWarriorAPIError):
            GeoWarriorClient._validate({"events": []})
        with self.assertRaises(GeoWarriorAPIError):
            GeoWarriorClient._validate({"bouts": []})

    def test_wrong_array_type_is_rejected(self):
        with self.assertRaises(GeoWarriorAPIError):
            GeoWarriorClient._validate({"events": {}, "bouts": []})


if __name__ == "__main__":
    unittest.main()
