from datetime import UTC
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from . import timewindows as tw
from .forms import SubmitEventForm
from .models import Category, City, Event

PAGE_SIZE = 30


def _filtered(request, city=None):
    """Apply the feed's query-string filters. Returns (queryset, state dict)."""
    when = request.GET.get("when", tw.DEFAULT)
    if when not in tw.WINDOWS:
        when = tw.DEFAULT
    city_slug = city.slug if city else request.GET.get("city", "")
    category_slug = request.GET.get("category", "")
    q = request.GET.get("q", "").strip()[:80]

    qs = Event.objects.public().during(when)
    if city_slug:
        qs = qs.filter(city__slug=city_slug)
    if category_slug:
        qs = qs.filter(category__slug=category_slug)
    if q:
        qs = qs.filter(
            Q(title__icontains=q) | Q(venue__name__icontains=q) | Q(venue__area__icontains=q) | Q(city__name__icontains=q)
        )
    state = {"when": when, "city": city_slug, "category": category_slug, "q": q}
    return qs.order_by("starts_at"), state


def feed(request, city_slug=None):
    city = get_object_or_404(City, slug=city_slug, is_active=True) if city_slug else None
    qs, state = _filtered(request, city)
    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))

    def link(**changes):
        params = {k: v for k, v in {**state, **changes}.items() if v}
        if city:
            params.pop("city", None)
        return "?" + urlencode(params) if params else "?"

    tabs = [{"key": k, "label": label, "url": link(when=k, page=None), "active": k == state["when"]}
            for k, label in tw.WINDOWS.items()]
    ctx = {
        "city": city,
        "state": state,
        "page": page,
        "tabs": tabs,
        "window_label": tw.WINDOWS[state["when"]],
        "headline": tw.HEADLINES[state["when"]],
        "next_url": link(page=page.next_page_number()) if page.has_next() else "",
        "cities": City.objects.filter(is_active=True),
        "categories": Category.objects.all(),
        "focus_search": request.GET.get("focus") == "search",
        "nav": "tonight" if state["when"] == tw.TONIGHT and not city else ("cities" if city else "home"),
    }
    unfiltered = not (state["category"] or state["q"]) and page.number == 1
    if unfiltered:
        featured = Event.objects.public().during(state["when"]).filter(is_featured=True)
        if city:
            featured = featured.filter(city=city)
        ctx["featured"] = featured.first()

    if request.headers.get("HX-Request"):
        template = "events/_rows.html" if request.GET.get("page") else "events/_results.html"
        return render(request, template, ctx)
    return render(request, "events/feed.html", ctx)


def cities(request):
    now = timezone.now()
    rows = []
    for city in City.objects.filter(is_active=True):
        count = Event.objects.public(now).filter(city=city).count()
        rows.append({"city": city, "count": count})
    return render(request, "events/cities.html", {"rows": rows, "nav": "cities"})


def _get_visible(request, slug):
    event = get_object_or_404(Event.objects.select_related("venue", "city", "category", "organiser"), slug=slug)
    # Staff can preview pending events from the admin; everyone else sees approved/cancelled only.
    if event.status not in (Event.Status.APPROVED, Event.Status.CANCELLED) and not request.user.is_staff:
        raise Http404
    return event


def detail(request, slug):
    event = _get_visible(request, slug)
    url = request.build_absolute_uri(event.get_absolute_url())
    start = timezone.localtime(event.starts_at)
    when_text = f"{start:%a} {start.day} {start:%b}, {start:%H:%M}"  # no %-d: it fails on Windows
    share_text = f"{event.title} · {when_text} · {event.venue.name}, {event.city.name}\n{url}"
    maps_query = ", ".join(p for p in [event.venue.name, event.venue.area, event.city.name, "Zimbabwe"] if p)
    if event.venue.maps_url:
        directions = event.venue.maps_url
    elif event.venue.lat is not None and event.venue.lng is not None:
        directions = f"https://www.google.com/maps/search/?api=1&query={event.venue.lat},{event.venue.lng}"
    else:
        directions = "https://www.google.com/maps/search/?api=1&query=" + quote(maps_query)
    end = timezone.localtime(event.effective_end)
    gcal = "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE",
        "text": event.title,
        "dates": f"{event.starts_at.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}/"
                 f"{event.effective_end.astimezone(UTC).strftime('%Y%m%dT%H%M%SZ')}",
        "location": maps_query,
        "details": url,
    })
    ctx = {
        "event": event,
        "url": url,
        "start": start,
        "end": end,
        "whatsapp_url": "https://wa.me/?text=" + quote(share_text),
        "directions_url": directions,
        "gcal_url": gcal,
        "og_image": request.build_absolute_uri(event.poster_large_url) if event.poster else "",
        "nav": "",
    }
    return render(request, "events/detail.html", ctx)


def _ics_escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def event_ics(request, slug):
    event = _get_visible(request, slug)
    fmt = "%Y%m%dT%H%M%SZ"
    url = request.build_absolute_uri(event.get_absolute_url())
    location = ", ".join(p for p in [event.venue.name, event.venue.area, event.city.name] if p)
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{settings.SITE_NAME}//Events//EN", "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:event-{event.pk}@{request.get_host()}",
        f"DTSTAMP:{timezone.now().astimezone(UTC).strftime(fmt)}",
        f"DTSTART:{event.starts_at.astimezone(UTC).strftime(fmt)}",
        f"DTEND:{event.effective_end.astimezone(UTC).strftime(fmt)}",
        f"SUMMARY:{_ics_escape(event.title)}",
        f"LOCATION:{_ics_escape(location)}",
        f"DESCRIPTION:{_ics_escape(url)}",
        f"URL:{url}",
        "END:VEVENT", "END:VCALENDAR",
    ]
    resp = HttpResponse("\r\n".join(lines) + "\r\n", content_type="text/calendar; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{event.slug}.ics"'
    return resp


def submit(request):
    if request.method == "POST":
        form = SubmitEventForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect("events:submit_thanks")
    else:
        form = SubmitEventForm()
    return render(request, "events/submit.html", {"form": form, "nav": "add"})


def submit_thanks(request):
    return render(request, "events/submit_thanks.html", {"nav": "add"})


@require_GET
@cache_control(public=True, max_age=300)
def api_events(request):
    """Read-only JSON of approved, upcoming events. Never includes organiser contact details."""
    if "when" in request.GET:
        qs, state = _filtered(request)
    else:
        qs = Event.objects.public().order_by("starts_at")
        if request.GET.get("city"):
            qs = qs.filter(city__slug=request.GET["city"])
        if request.GET.get("category"):
            qs = qs.filter(category__slug=request.GET["category"])
    qs = qs.select_related("venue", "city", "category", "organiser")
    try:
        limit = max(1, min(int(request.GET.get("limit", 100)), 500))
    except ValueError:
        limit = 100
    data = [
        {
            "id": e.pk,
            "slug": e.slug,
            "title": e.title,
            "url": request.build_absolute_uri(e.get_absolute_url()),
            "category": {"slug": e.category.slug, "name": e.category.name},
            "city": {"slug": e.city.slug, "name": e.city.name},
            "venue": {
                "name": e.venue.name, "area": e.venue.area,
                "lat": float(e.venue.lat) if e.venue.lat is not None else None,
                "lng": float(e.venue.lng) if e.venue.lng is not None else None,
            },
            "starts_at": e.starts_at.isoformat(),
            "ends_at": e.ends_at.isoformat() if e.ends_at else None,
            "price_min_usd": str(e.price_min_usd) if e.price_min_usd is not None else None,
            "price_label": e.price_label,
            "poster": request.build_absolute_uri(e.poster_large_url) if e.poster else None,
            "tickets_url": e.tickets_url or None,
            "organiser": e.organiser.name if e.organiser else None,
            "is_featured": e.is_featured,
        }
        for e in qs[:limit]
    ]
    return JsonResponse({"count": len(data), "results": data})
