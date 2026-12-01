"""Create cities, categories and ~20 clearly fake sample events for December 2026.

Safe to run more than once: reference data is upserted, and sample events
(all titled "[SAMPLE] …") are deleted and recreated. Real events are never touched.

    python manage.py seed_events
    python manage.py seed_events --clear   # only remove the samples
    python manage.py seed_events --no-samples   # production: cities and categories only
"""

from datetime import datetime, timedelta
from decimal import Decimal

import io
import random

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from events.models import Category, City, Event, Organiser, Venue
from events.posters import delete_renditions

PREFIX = "[SAMPLE] "

CITIES = [("Harare", "harare"), ("Bulawayo", "bulawayo"), ("Victoria Falls", "victoria-falls"), ("Mutare", "mutare")]
CATEGORIES = [
    ("Music", "music"), ("Club nights", "club-nights"), ("Festivals", "festivals"), ("Comedy", "comedy"),
    ("Food & braai", "food-braai"), ("Family", "family"), ("Arts", "arts"),
]
# Fictional venues: names are invented so nobody mistakes samples for real listings.
VENUES = [
    ("Sample Hall", "Avondale", "Harare"),
    ("Example Gardens", "Borrowdale", "Harare"),
    ("Test Lounge", "Belgravia", "Harare"),
    ("Placeholder Grounds", "Hillside", "Bulawayo"),
    ("Demo Deck", "Suburbs", "Bulawayo"),
    ("Mock River Club", "Town", "Victoria Falls"),
    ("Dummy Arts Centre", "Murambi", "Mutare"),
]

# (title, category slug, venue index, month, day, hour, minute, hours long or None, price or None)
EVENTS = [
    ("Afro Night Live", "club-nights", 0, 12, 4, 22, 0, 6, "10"),
    ("Sundowner Jazz Session", "music", 1, 12, 5, 16, 0, 4, "15"),
    ("Kids' Festive Fun Day", "family", 1, 12, 6, 10, 0, 6, "0"),
    ("Open Mic Comedy", "comedy", 2, 12, 10, 19, 30, 3, "5"),
    ("Braai & Beats Sunday", "food-braai", 3, 12, 13, 12, 0, 8, "8"),
    ("Amapiano Takeover", "club-nights", 4, 12, 11, 21, 0, None, "10"),
    ("Riverside Acoustic Evening", "music", 5, 12, 12, 17, 0, 4, None),
    ("Pop-up Art Market", "arts", 6, 12, 12, 9, 0, 7, "0"),
    ("Sungura Revival Night", "music", 0, 12, 17, 20, 0, 5, "12"),
    ("Festive Gospel Concert", "music", 1, 12, 18, 18, 0, 4, "5"),
    ("Homecoming Field Day", "festivals", 1, 12, 19, 11, 0, 12, "20"),
    ("Stand-up Christmas Special", "comedy", 3, 12, 19, 19, 0, 3, "10"),
    ("Christmas Eve Carols", "family", 6, 12, 24, 18, 0, 3, "0"),
    ("Boxing Day Braai", "food-braai", 2, 12, 26, 12, 0, 9, "15"),
    ("Falls Sunset Sessions", "music", 5, 12, 27, 16, 0, 5, "25"),
    ("Photography Exhibition Opening", "arts", 2, 12, 29, 18, 0, 3, "0"),
    ("NYE Countdown Party", "club-nights", 0, 12, 31, 20, 0, 10, "30"),
    ("NYE Riverside Fireworks", "festivals", 5, 12, 31, 19, 0, 8, "40"),
    ("Bulawayo NYE Street Jam", "festivals", 4, 12, 31, 18, 0, 10, "0"),
    ("New Year's Day Recovery Brunch", "food-braai", 1, 1, 1, 11, 0, 5, "18"),
]


PALETTES = [("#1d3b2a", "#e8c547"), ("#3b0f2e", "#ff9fd2"), ("#0b2a4a", "#7fd1ff"), ("#4a1a06", "#ffb26b"),
            ("#151515", "#f4ede0"), ("#2c1d4f", "#c9b6ff"), ("#08332f", "#5ff2c6"), ("#3a2a05", "#ffd84a")]


def sample_poster(i: int) -> ContentFile:
    """An abstract placeholder poster stamped SAMPLE, so the feed can be judged with images."""
    from PIL import Image, ImageDraw

    bg, fg = PALETTES[i % len(PALETTES)]
    rnd = random.Random(i)
    img = Image.new("RGB", (800, 1000), bg)
    d = ImageDraw.Draw(img)
    kind = i % 4
    if kind == 0:
        for k in range(7):
            r = 80 + k * 55
            cx, cy = 300 + rnd.randint(0, 200), 380 + rnd.randint(0, 120)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fg, width=10 + rnd.randint(0, 14))
    elif kind == 1:
        for k in range(14):
            top = 120 + rnd.randint(0, 500)
            d.rectangle([k * 58, top, k * 58 + 38, 1000], fill=fg if rnd.random() > 0.4 else "#000000")
    elif kind == 2:
        d.ellipse([170, 200, 630, 660], fill=fg)
        for k in range(7):
            d.rectangle([0, 450 + k * 36, 800, 450 + k * 36 + 14], fill=bg)
    else:
        for x in range(8):
            for y in range(10):
                if rnd.random() > 0.45:
                    d.rectangle([x * 100 + 14, y * 100 + 14, x * 100 + 86, y * 100 + 86], fill=fg)
    d.rectangle([0, 900, 800, 1000], fill=bg)
    d.text((40, 930), "SAMPLE POSTER", fill=fg, font_size=40)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    return ContentFile(buf.getvalue(), name=f"sample-{i:02d}.jpg")


class Command(BaseCommand):
    help = "Create cities, categories and ~20 clearly fake sample events (December 2026)."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Only delete sample events, then stop.")
        parser.add_argument(
            "--no-samples", action="store_true",
            help="Create cities and categories only (for a live site). No fake venues or events.",
        )

    @transaction.atomic
    def handle(self, *args, clear=False, no_samples=False, **opts):
        samples = Event.objects.filter(title__startswith=PREFIX)
        for e in samples.exclude(poster=""):
            delete_renditions(e.poster.name)
            e.poster.delete(save=False)
        deleted, _ = samples.delete()
        if clear:
            self.stdout.write(self.style.SUCCESS(f"Removed {deleted} sample event(s)."))
            return

        cities = {}
        for order, (name, slug) in enumerate(CITIES):
            cities[name], _ = City.objects.update_or_create(slug=slug, defaults={"name": name, "sort_order": order})
        cats = {}
        for order, (name, slug) in enumerate(CATEGORIES):
            cats[slug], _ = Category.objects.update_or_create(slug=slug, defaults={"name": name, "sort_order": order})
        if no_samples:
            self.stdout.write(self.style.SUCCESS(
                f"Created or updated {len(CITIES)} cities and {len(CATEGORIES)} categories. No sample events."
            ))
            return
        venues = [
            Venue.objects.get_or_create(name=name, area=area, city=cities[city])[0] for name, area, city in VENUES
        ]
        organiser, _ = Organiser.objects.get_or_create(
            name="Sample Promotions (fake)", defaults={"instagram": "example"}
        )

        for i, (title, cat, v, month, day, hour, minute, hours, price) in enumerate(EVENTS):
            year = 2026 if month == 12 else 2027
            starts = timezone.make_aware(datetime(year, month, day, hour, minute))
            event = Event(
                title=PREFIX + title,
                category=cats[cat],
                venue=venues[v],
                organiser=organiser,
                starts_at=starts,
                ends_at=starts + timedelta(hours=hours) if hours else None,
                price_min_usd=Decimal(price) if price is not None else None,
                price_note="Sample listing — not a real event.",
                description=(
                    "This is a made-up sample event for testing the site. "
                    "It is not real; please don't turn up."
                ),
                status=Event.Status.APPROVED,
                is_featured=(i == 10),
                approved_at=timezone.now(),
            )
            if i % 5 != 4:  # leave a few without posters, as real listings will be
                event.poster = sample_poster(i)
            event.save()

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(CITIES)} cities, {len(CATEGORIES)} categories, {len(VENUES)} venues "
            f"and {len(EVENTS)} sample events (replaced {deleted})."
        ))
