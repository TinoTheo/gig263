import re
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class City(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "cities"

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Venue(models.Model):
    name = models.CharField(max_length=120)
    area = models.CharField(max_length=80, blank=True, help_text="Suburb or district, e.g. Avondale")
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="venues")
    address = models.CharField(max_length=200, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    maps_url = models.URLField(blank=True, help_text="Optional Google Maps link; overrides the generated one")

    class Meta:
        ordering = ["city", "name"]
        constraints = [
            models.UniqueConstraint(fields=["name", "area", "city"], name="venue_unique_name_area_city"),
        ]

    def __str__(self):
        return f"{self.name}, {self.area}" if self.area else self.name


def normalise_whatsapp(raw: str) -> str:
    """Return a WhatsApp number as international digits, e.g. '263771234567'.

    Accepts local Zimbabwe formats ('0771 234 567'), '+263…' and '00263…'.
    Returns '' for empty input.
    """
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        return ""
    if digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = "263" + digits[1:]
    return digits


class Organiser(models.Model):
    name = models.CharField(max_length=120)
    # Private: never rendered on public pages or in the API.
    whatsapp = models.CharField(
        max_length=20, unique=True, null=True, blank=True,
        help_text="Private. International digits, e.g. 263771234567",
    )
    email = models.EmailField(blank=True, help_text="Private")
    instagram = models.CharField(max_length=60, blank=True, help_text="Handle without @")
    verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.whatsapp = normalise_whatsapp(self.whatsapp) or None
        self.instagram = (self.instagram or "").lstrip("@").strip()
        super().save(*args, **kwargs)


class EventQuerySet(models.QuerySet):
    def approved(self):
        return self.filter(status=Event.Status.APPROVED)

    def upcoming(self, now=None):
        """Events that haven't finished yet."""
        now = now or timezone.now()
        return self.filter(
            models.Q(ends_at__gte=now) | models.Q(ends_at__isnull=True, starts_at__gte=now - Event.ASSUMED_DURATION)
        )

    def overlapping(self, start, end):
        """Events running at any point in [start, end)."""
        return self.filter(starts_at__lt=end).filter(
            models.Q(ends_at__gt=start)
            | models.Q(ends_at__isnull=True, starts_at__gt=start - Event.ASSUMED_DURATION)
        )

    def during(self, when, now=None):
        from .timewindows import window

        return self.overlapping(*window(when, now))

    def public(self, now=None):
        return self.approved().upcoming(now).select_related("venue", "city", "category")


class Event(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    # When an event has no end time, treat it as running this long.
    ASSUMED_DURATION = timedelta(hours=6)

    title = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    # db_index off: the composite (category, starts_at) index covers lookups.
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="events", db_index=False)
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="events")
    # Copied from venue on save, so (city, starts_at) can be indexed directly.
    city = models.ForeignKey(
        City, on_delete=models.PROTECT, related_name="events", editable=False, db_index=False
    )
    organiser = models.ForeignKey(
        Organiser, on_delete=models.SET_NULL, null=True, blank=True, related_name="events"
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)

    price_min_usd = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Lowest entry price in US$. 0 = free, empty = price TBC.",
    )
    price_note = models.CharField(max_length=120, blank=True, help_text='e.g. "VIP $50", "Free before 9pm"')

    description = models.TextField(blank=True)
    poster = models.ImageField(upload_to="posters/%Y/%m/", blank=True)
    tickets_url = models.URLField(blank=True)

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    is_featured = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_events", editable=False,
    )
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)
    rejection_reason = models.CharField(max_length=200, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at"]
        indexes = [
            models.Index(fields=["status", "starts_at"], name="event_status_starts"),
            models.Index(fields=["city", "starts_at"], name="event_city_starts"),
            models.Index(fields=["category", "starts_at"], name="event_category_starts"),
        ]

    def __str__(self):
        return self.title

    # --- validation and saving --------------------------------------------

    def clean(self):
        if self.ends_at and self.starts_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "The end time must be after the start time."})
        if self.price_min_usd is not None and self.price_min_usd < 0:
            raise ValidationError({"price_min_usd": "Price can't be negative."})

    def save(self, *args, **kwargs):
        if self.venue_id:
            self.city_id = self.venue.city_id
        if not self.slug:
            self.slug = self._unique_slug()
        poster_changed = bool(self.poster) and not getattr(self.poster, "_committed", True)
        if poster_changed:
            from .posters import shrink_original

            shrunk = shrink_original(self.poster.file)
            self.poster.save(shrunk.name, shrunk, save=False)
        super().save(*args, **kwargs)
        if poster_changed:
            from .posters import make_renditions

            make_renditions(self.poster.name)

    def get_absolute_url(self):
        return reverse("events:detail", kwargs={"slug": self.slug})

    def _unique_slug(self):
        local_date = timezone.localtime(self.starts_at).date().isoformat()
        base = f"{slugify(self.title)[:140].strip('-') or 'event'}-{local_date}"
        slug, n = base, 2
        while Event.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug, n = f"{base}-{n}", n + 1
        return slug

    # --- display helpers ---------------------------------------------------

    @property
    def is_free(self):
        return self.price_min_usd is not None and self.price_min_usd == Decimal("0")

    @property
    def price_label(self):
        if self.price_min_usd is None:
            return "Price TBC"
        if self.is_free:
            return "Free"
        amount = self.price_min_usd
        text = f"{amount:.0f}" if amount == amount.to_integral() else f"{amount:.2f}"
        return f"US${text}"

    @property
    def poster_thumb_url(self):
        from .posters import rendition_url

        return rendition_url(self.poster, "thumb")

    @property
    def poster_large_url(self):
        from .posters import rendition_url

        return rendition_url(self.poster, "large")

    @property
    def effective_end(self):
        return self.ends_at or self.starts_at + self.ASSUMED_DURATION
