from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from events.models import Event, Organiser, normalise_whatsapp

from .factories import harare, make_event


class NormaliseWhatsappTests(TestCase):
    def test_formats(self):
        self.assertEqual(normalise_whatsapp("0771 234 567"), "263771234567")
        self.assertEqual(normalise_whatsapp("+263 77 123 4567"), "263771234567")
        self.assertEqual(normalise_whatsapp("00263771234567"), "263771234567")
        self.assertEqual(normalise_whatsapp(""), "")

    def test_organiser_matched_by_number(self):
        Organiser.objects.create(name="A", whatsapp="0771 234 567")
        with self.assertRaises(Exception):
            Organiser.objects.create(name="B", whatsapp="+263771234567")

    def test_blank_numbers_do_not_collide(self):
        Organiser.objects.create(name="A")
        Organiser.objects.create(name="B", whatsapp="")
        self.assertEqual(Organiser.objects.filter(whatsapp__isnull=True).count(), 2)


class EventTests(TestCase):
    def test_city_copied_from_venue(self):
        e = make_event(city="Bulawayo")
        self.assertEqual(e.city.name, "Bulawayo")

    def test_slug_uses_harare_date_and_is_unique(self):
        # 23:30 UTC on 18 Dec is 01:30 on 19 Dec in Harare.
        a = make_event("Afro Night!", starts_at=harare(2026, 12, 19, 1, 30))
        b = make_event("Afro Night!", starts_at=harare(2026, 12, 19, 22, 0))
        self.assertEqual(a.slug, "afro-night-2026-12-19")
        self.assertEqual(b.slug, "afro-night-2026-12-19-2")

    def test_price_label(self):
        e = make_event()
        self.assertEqual(e.price_label, "Price TBC")
        e.price_min_usd = Decimal("0")
        self.assertEqual(e.price_label, "Free")
        e.price_min_usd = Decimal("10.00")
        self.assertEqual(e.price_label, "US$10")
        e.price_min_usd = Decimal("7.50")
        self.assertEqual(e.price_label, "US$7.50")

    def test_end_before_start_is_invalid(self):
        e = make_event()
        e.ends_at = e.starts_at
        with self.assertRaises(ValidationError):
            e.clean()

    def test_public_hides_pending_and_past(self):
        now = harare(2026, 12, 10, 12, 0)
        make_event("Pending", starts_at=harare(2026, 12, 12, 20, 0), status=Event.Status.PENDING)
        make_event("Past", starts_at=harare(2026, 12, 1, 20, 0))
        make_event("Running", starts_at=harare(2026, 12, 10, 9, 0))  # within assumed 6h
        make_event("Future", starts_at=harare(2026, 12, 12, 20, 0))
        titles = set(Event.objects.public(now).values_list("title", flat=True))
        self.assertEqual(titles, {"Running", "Future"})
