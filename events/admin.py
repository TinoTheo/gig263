from django.contrib import admin, messages
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone
from django.utils.html import format_html

from . import timewindows as tw
from .models import Category, City, Event, Organiser, Venue


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "is_active", "sort_order"]
    list_editable = ["is_active", "sort_order"]
    prepopulated_fields = {"slug": ["name"]}
    search_fields = ["name"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "sort_order"]
    list_editable = ["sort_order"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ["name", "area", "city"]
    list_filter = ["city"]
    search_fields = ["name", "area", "city__name"]


@admin.register(Organiser)
class OrganiserAdmin(admin.ModelAdmin):
    list_display = ["name", "whatsapp_link", "email", "instagram", "verified", "created_at"]
    list_filter = ["verified"]
    search_fields = ["name", "whatsapp", "email", "instagram"]

    @admin.display(description="WhatsApp")
    def whatsapp_link(self, obj):
        if not obj.whatsapp:
            return "—"
        return format_html('<a href="https://wa.me/{}" target="_blank" rel="noopener">+{}</a>', obj.whatsapp, obj.whatsapp)


class StatusFilter(admin.SimpleListFilter):
    """Like the default status filter, with a count of pending events in the label."""

    title = "status"
    parameter_name = "status"

    def lookups(self, request, model_admin):
        pending = Event.objects.filter(status=Event.Status.PENDING).count()
        return [
            (value, f"{label} ({pending})" if value == Event.Status.PENDING else label)
            for value, label in Event.Status.choices
        ]

    def queryset(self, request, queryset):
        return queryset.filter(status=self.value()) if self.value() else queryset


class WhenFilter(admin.SimpleListFilter):
    """Filter by the site's own time windows; works on any database."""

    title = "when"
    parameter_name = "when"

    def lookups(self, request, model_admin):
        return [("upcoming", "Upcoming"), ("past", "Past"), *tw.WINDOWS.items()]

    def queryset(self, request, queryset):
        value = self.value()
        if value == "upcoming":
            return queryset.upcoming()
        if value == "past":
            return queryset.exclude(pk__in=queryset.upcoming().values("pk"))
        if value in tw.WINDOWS:
            return queryset.during(value)
        return queryset


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "starts_local", "city", "category", "price_label", "status_badge", "is_featured"]
    # No date_hierarchy: it needs MySQL time-zone tables, which hosts may not load.
    list_filter = [StatusFilter, WhenFilter, "city", "category", "is_featured"]
    search_fields = ["title", "venue__name", "venue__area", "city__name", "organiser__name"]
    autocomplete_fields = ["venue", "organiser"]
    readonly_fields = ["city", "approved_by", "approved_at", "created_at", "updated_at", "poster_preview"]
    actions = ["approve", "reject", "mark_cancelled"]
    list_per_page = 50
    fieldsets = [
        (None, {"fields": ["status", "rejection_reason", "is_featured"]}),
        ("Event", {"fields": ["title", "slug", "category", "starts_at", "ends_at", "description"]}),
        ("Where", {"fields": ["venue", "city"]}),
        ("Entry", {"fields": ["price_min_usd", "price_note", "tickets_url"]}),
        ("Poster", {"fields": ["poster", "poster_preview"]}),
        ("Organiser", {"fields": ["organiser"]}),
        ("Audit", {"classes": ["collapse"], "fields": ["approved_by", "approved_at", "created_at", "updated_at"]}),
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("city", "category", "venue")

    def get_ordering(self, request):
        # Pending first, then soonest.
        pending_first = Case(
            When(status=Event.Status.PENDING, then=Value(0)), default=Value(1), output_field=IntegerField()
        )
        return [pending_first.asc(), "starts_at"]

    @admin.display(description="Starts", ordering="starts_at")
    def starts_local(self, obj):
        return timezone.localtime(obj.starts_at).strftime("%a %d %b %Y, %H:%M")

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        colours = {"pending": "#b45309", "approved": "#15803d", "rejected": "#b91c1c", "cancelled": "#6b7280"}
        return format_html(
            '<strong style="color:{}">{}</strong>', colours.get(obj.status, "#000"), obj.get_status_display()
        )

    @admin.display(description="Preview")
    def poster_preview(self, obj):
        if not obj.poster:
            return "No poster"
        return format_html('<img src="{}" style="max-width:240px;height:auto">', obj.poster.url)

    def save_model(self, request, obj, form, change):
        if obj.status == Event.Status.APPROVED and not obj.approved_at:
            obj.approved_by, obj.approved_at = request.user, timezone.now()
        super().save_model(request, obj, form, change)

    @admin.action(description="Approve selected events")
    def approve(self, request, queryset):
        n = queryset.exclude(status=Event.Status.APPROVED).update(
            status=Event.Status.APPROVED, approved_by=request.user, approved_at=timezone.now(), rejection_reason=""
        )
        self.message_user(request, f"Approved {n} event(s).", messages.SUCCESS)

    @admin.action(description="Reject selected events")
    def reject(self, request, queryset):
        n = queryset.update(status=Event.Status.REJECTED)
        self.message_user(request, f"Rejected {n} event(s). Add a reason on each event if you'll follow up.", messages.WARNING)

    @admin.action(description="Mark selected events as cancelled")
    def mark_cancelled(self, request, queryset):
        n = queryset.update(status=Event.Status.CANCELLED)
        self.message_user(request, f"Marked {n} event(s) as cancelled.", messages.WARNING)
