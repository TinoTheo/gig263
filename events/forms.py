from datetime import datetime, timedelta
from decimal import Decimal

from django import forms
from django.core.validators import FileExtensionValidator
from django.db import transaction
from django.utils import timezone
from PIL import Image

from .models import Category, City, Event, Organiser, Venue, normalise_whatsapp

MAX_POSTER_MB = 5


class SubmitEventForm(forms.Form):
    """Public organiser form. Creates a pending Event; nothing is public until approved."""

    # 01 · The event
    title = forms.CharField(label="Event name", max_length=140)
    category = forms.ModelChoiceField(label="Category", queryset=Category.objects.all(), empty_label="Choose…")
    date = forms.DateField(label="Date", widget=forms.DateInput(attrs={"type": "date"}))
    start_time = forms.TimeField(label="Starts", widget=forms.TimeInput(attrs={"type": "time"}))
    end_time = forms.TimeField(label="Ends", required=False, widget=forms.TimeInput(attrs={"type": "time"}),
                               help_text="Optional. Past midnight is fine.")
    poster = forms.ImageField(
        label="Poster", required=False,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
        widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )
    description = forms.CharField(label="About the event", required=False, max_length=2000,
                                  widget=forms.Textarea(attrs={"rows": 4}))

    # 02 · Where
    venue = forms.CharField(label="Venue", max_length=120)
    area = forms.CharField(label="Area", max_length=80, required=False, help_text="Suburb, e.g. Avondale")
    city = forms.ModelChoiceField(label="City", queryset=City.objects.filter(is_active=True), empty_label="Choose…")
    price = forms.DecimalField(label="Entry, US$", required=False, min_value=Decimal("0"), max_digits=8,
                               decimal_places=2, help_text="0 if free. Leave empty if not decided.",
                               widget=forms.NumberInput(attrs={"inputmode": "decimal", "step": "any"}))
    tickets_url = forms.URLField(label="Ticket link", required=False, assume_scheme="https")

    # 03 · You
    organiser_name = forms.CharField(label="Your name or company", max_length=120)
    whatsapp = forms.CharField(label="Your WhatsApp number", max_length=25,
                               help_text="Only our team sees this, to confirm details.",
                               widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}))

    # Spam trap: hidden from people, filled in by bots.
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "sel")
            elif not isinstance(widget, forms.FileInput):
                widget.attrs.setdefault("class", "inp")
            if field.help_text:
                widget.attrs.setdefault("aria-describedby", f"id_{name}-hint")

    def clean_whatsapp(self):
        number = normalise_whatsapp(self.cleaned_data["whatsapp"])
        if not 9 <= len(number) <= 15:
            raise forms.ValidationError("Enter a WhatsApp number, e.g. 077 123 4567 or +263 77 123 4567.")
        return number

    def clean_poster(self):
        poster = self.cleaned_data.get("poster")
        if poster and poster.size > MAX_POSTER_MB * 1024 * 1024:
            raise forms.ValidationError(f"Poster is too big. Keep it under {MAX_POSTER_MB} MB.")
        if poster:
            try:
                with Image.open(poster) as img:
                    if img.width * img.height > 40_000_000:
                        raise forms.ValidationError("That image is too large.")
            finally:
                poster.seek(0)
        return poster

    def clean(self):
        data = super().clean()
        if data.get("website"):
            raise forms.ValidationError("Something went wrong. Please try again.")
        date, start = data.get("date"), data.get("start_time")
        if date and start:
            starts_at = timezone.make_aware(datetime.combine(date, start))
            if starts_at < timezone.now():
                self.add_error("date", "That date and time has already passed.")
            data["starts_at"] = starts_at
            end = data.get("end_time")
            if end:
                ends_at = timezone.make_aware(datetime.combine(date, end))
                if ends_at <= starts_at:  # e.g. 22:00 → 04:00 means the next morning
                    ends_at += timedelta(days=1)
                data["ends_at"] = ends_at
        return data

    @transaction.atomic
    def save(self):
        d = self.cleaned_data
        organiser, _ = Organiser.objects.get_or_create(whatsapp=d["whatsapp"], defaults={"name": d["organiser_name"]})
        venue, _ = Venue.objects.get_or_create(
            name__iexact=d["venue"].strip(), area__iexact=d["area"].strip(), city=d["city"],
            defaults={"name": d["venue"].strip(), "area": d["area"].strip()},
        )
        event = Event(
            title=d["title"].strip(),
            category=d["category"],
            venue=venue,
            organiser=organiser,
            starts_at=d["starts_at"],
            ends_at=d.get("ends_at"),
            price_min_usd=d.get("price"),
            description=d.get("description", "").strip(),
            tickets_url=d.get("tickets_url", ""),
            status=Event.Status.PENDING,
        )
        if d.get("poster"):
            event.poster = d["poster"]
        event.save()
        return event
