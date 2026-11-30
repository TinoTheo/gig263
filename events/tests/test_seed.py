from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from events.models import Event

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
