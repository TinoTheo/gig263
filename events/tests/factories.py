from datetime import datetime

from django.utils import timezone

from events.models import Category, City, Event, Venue


def harare(*args):
    """Aware datetime in Africa/Harare, e.g. harare(2026, 12, 19, 22, 0)."""
    return timezone.make_aware(datetime(*args))


def make_event(title="Test night", starts_at=None, status=Event.Status.APPROVED, city="Harare", **kw):
    city_obj, _ = City.objects.get_or_create(name=city, defaults={"slug": city.lower().replace(" ", "-")})
    cat, _ = Category.objects.get_or_create(name="Music", defaults={"slug": "music"})
    venue, _ = Venue.objects.get_or_create(name=f"{city} Hall", city=city_obj)
    return Event.objects.create(
        title=title, starts_at=starts_at or harare(2026, 12, 19, 20, 0),
        status=status, category=kw.pop("category", cat), venue=kw.pop("venue", venue), **kw,
    )
