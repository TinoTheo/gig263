from django.test import TestCase

from events import timewindows as tw
from events.models import Event

from .factories import harare, make_event


class WindowTests(TestCase):
    def test_tonight_runs_to_six_am(self):
        now = harare(2026, 12, 18, 15, 0)  # Friday afternoon
        self.assertEqual(tw.window(tw.TONIGHT, now), (now, harare(2026, 12, 19, 6, 0)))

    def test_tonight_after_midnight_is_still_last_night(self):
        now = harare(2026, 12, 19, 2, 0)
        self.assertEqual(tw.window(tw.TONIGHT, now)[1], harare(2026, 12, 19, 6, 0))

    def test_weekend_from_a_tuesday(self):
        now = harare(2026, 12, 15, 10, 0)
        self.assertEqual(tw.window(tw.WEEKEND, now), (harare(2026, 12, 18, 17, 0), harare(2026, 12, 21, 6, 0)))

    def test_weekend_on_a_saturday_starts_now(self):
        now = harare(2026, 12, 19, 14, 0)
        self.assertEqual(tw.window(tw.WEEKEND, now), (now, harare(2026, 12, 21, 6, 0)))

    def test_weekend_sunday_small_hours_still_counts(self):
        now = harare(2026, 12, 21, 1, 0)  # Monday 01:00 = Sunday night
        self.assertEqual(tw.window(tw.WEEKEND, now)[1], harare(2026, 12, 21, 6, 0))

    def test_festive_in_january_is_current_season(self):
        now = harare(2027, 1, 10, 12, 0)
        self.assertEqual(tw.window(tw.FESTIVE, now), (now, harare(2027, 2, 1, 6, 0)))

    def test_festive_in_november_is_coming_season(self):
        now = harare(2026, 11, 30, 12, 0)
        self.assertEqual(tw.window(tw.FESTIVE, now), (harare(2026, 12, 1, 0, 0), harare(2027, 2, 1, 6, 0)))

    def test_nye(self):
        now = harare(2026, 12, 1, 12, 0)
        self.assertEqual(tw.window(tw.NYE, now), (harare(2026, 12, 31, 12, 0), harare(2027, 1, 1, 6, 0)))
        now = harare(2027, 1, 1, 3, 0)  # still the party
        self.assertEqual(tw.window(tw.NYE, now), (now, harare(2027, 1, 1, 6, 0)))

    def test_unknown_window(self):
        with self.assertRaises(ValueError):
            tw.window("someday")


class DuringTests(TestCase):
    def test_tonight_includes_event_in_progress(self):
        now = harare(2026, 12, 19, 23, 0)
        make_event("Started at 9", starts_at=harare(2026, 12, 19, 21, 0))
        make_event("Ended at 10", starts_at=harare(2026, 12, 19, 18, 0), ends_at=harare(2026, 12, 19, 22, 0))
        make_event("Tomorrow", starts_at=harare(2026, 12, 20, 20, 0))
        titles = set(Event.objects.during(tw.TONIGHT, now).values_list("title", flat=True))
        self.assertEqual(titles, {"Started at 9"})
