from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from events.models import Category, City, Event, Venue

from .factories import make_event


class SeedTests(TestCase):
    def test_seed_is_repeatable_and_leaves_real_events(self):
        real = make_event("A real event")
        call_command("seed_events", stdout=StringIO())
        call_command("seed_events", stdout=StringIO())
        samples = Event.objects.filter(title__startswith="[SAMPLE] ")
        self.assertEqual(samples.count(), 20)
        self.assertTrue(Event.objects.filter(pk=real.pk).exists())
        call_command("seed_events", clear=True, stdout=StringIO())
        self.assertFalse(Event.objects.filter(title__startswith="[SAMPLE] ").exists())
        self.assertTrue(Event.objects.filter(pk=real.pk).exists())

    def test_no_samples_creates_reference_data_only(self):
        call_command("seed_events", no_samples=True, stdout=StringIO())
        self.assertEqual(City.objects.count(), 4)
        self.assertEqual(Category.objects.count(), 7)
        self.assertFalse(Event.objects.exists())
        self.assertFalse(Venue.objects.exists())
