import unittest
from datetime import datetime, timedelta, timezone

from bot import (
    display_date,
    is_completed,
    is_upcoming_or_live,
    parse_date,
    render_bouts,
    render_events,
)


class FormatterTests(unittest.TestCase):
    def test_parse_date_handles_z_suffix(self):
        self.assertIsNotNone(parse_date("2026-12-27T10:00:00Z"))

    def test_html_is_escaped_in_bout_names(self):
        result = render_bouts([{
            "fighter_a_name": "<script>",
            "fighter_b_name": "Fighter B",
            "event_name": {"en": "Test"},
        }])
        self.assertNotIn("<script>", result)
        self.assertIn("&lt;script&gt;", result)

    def test_live_event_is_upcoming(self):
        self.assertTrue(is_upcoming_or_live({"status": "live"}))

    def test_completed_status(self):
        self.assertTrue(is_completed({"status": "completed"}))

    def test_past_event_is_not_upcoming(self):
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        event = {"status": "scheduled", "starts_at": past}
        self.assertFalse(is_upcoming_or_live(event))
        self.assertTrue(is_completed(event))

    def test_render_events_empty(self):
        self.assertIn("No upcoming", render_events([]))

    def test_bouts_from_completed_events_are_hidden_even_if_bout_is_scheduled(self):
        result = render_bouts([{
            "fighter_a_name": "Old Fighter",
            "fighter_b_name": "Other Fighter",
            "status": "scheduled",
            "event_status": "completed",
        }])
        self.assertNotIn("Old Fighter", result)

    def test_bouts_from_cancelled_or_postponed_events_are_hidden(self):
        for parent_status in ("cancelled", "postponed"):
            with self.subTest(parent_status=parent_status):
                result = render_bouts([{
                    "fighter_a_name": "Hidden Fighter",
                    "status": "scheduled",
                    "event_status": parent_status,
                }])
                self.assertNotIn("Hidden Fighter", result)

    def test_weight_class_uses_localized_label(self):
        result = render_bouts([{
            "fighter_a_name": "Fighter A",
            "fighter_b_name": "Fighter B",
            "weight_class": {"en": "Lightweight", "ka": "მსუბუქი წონა"},
        }])
        self.assertIn("Lightweight", result)
        self.assertNotIn("{'en':", result)


if __name__ == "__main__":
    unittest.main()
