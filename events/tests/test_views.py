import json
import shutil
import tempfile
from io import BytesIO
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from events.models import Category, City, Event, Organiser

from .factories import harare, make_event

NOW = harare(2026, 12, 18, 12, 0)  # a Friday


def jpeg(w=1200, h=900):
    buf = BytesIO()
    Image.new("RGB", (w, h), "#336699").save(buf, "JPEG")
    return SimpleUploadedFile("poster.jpg", buf.getvalue(), content_type="image/jpeg")


@mock.patch("django.utils.timezone.now", lambda: NOW)
class FeedTests(TestCase):
    def setUp(self):
        self.tonight = make_event("Friday Jazz", starts_at=harare(2026, 12, 18, 20, 0))
        self.sunday = make_event("Sunday Braai", starts_at=harare(2026, 12, 20, 12, 0), city="Bulawayo")
        self.nye = make_event("NYE Party", starts_at=harare(2026, 12, 31, 21, 0))
        make_event("Pending Gig", starts_at=harare(2026, 12, 18, 21, 0), status=Event.Status.PENDING)

    def titles(self, resp):
        return [e.title for e in resp.context["page"].object_list]

    def test_tabs(self):
        url = reverse("events:feed")
        self.assertEqual(self.titles(self.client.get(url, {"when": "tonight"})), ["Friday Jazz"])
        self.assertEqual(self.titles(self.client.get(url, {"when": "weekend"})), ["Friday Jazz", "Sunday Braai"])
        self.assertEqual(self.titles(self.client.get(url, {"when": "nye"})), ["NYE Party"])

    def test_pending_never_shown(self):
        resp = self.client.get(reverse("events:feed"), {"when": "festive"})
        self.assertNotContains(resp, "Pending Gig")

    def test_city_filter_and_city_page(self):
        resp = self.client.get(reverse("events:feed"), {"when": "festive", "city": "bulawayo"})
        self.assertEqual(self.titles(resp), ["Sunday Braai"])
        resp = self.client.get(reverse("events:city", args=["bulawayo"]), {"when": "festive"})
        self.assertEqual(self.titles(resp), ["Sunday Braai"])

    def test_search(self):
        resp = self.client.get(reverse("events:feed"), {"when": "festive", "q": "braai"})
        self.assertEqual(self.titles(resp), ["Sunday Braai"])

    def test_htmx_returns_partial(self):
        resp = self.client.get(reverse("events:feed"), {"when": "festive"}, HTTP_HX_REQUEST="true")
        self.assertTemplateUsed(resp, "events/_results.html")
        self.assertNotContains(resp, "<html")

    def test_bad_window_falls_back(self):
        resp = self.client.get(reverse("events:feed"), {"when": "nonsense"})
        self.assertEqual(resp.status_code, 200)

    def test_cities_index(self):
        resp = self.client.get(reverse("events:cities"))
        self.assertContains(resp, "Bulawayo")


@mock.patch("django.utils.timezone.now", lambda: NOW)
class DetailTests(TestCase):
    def test_detail_actions_and_og(self):
        e = make_event("Afro Night", starts_at=harare(2026, 12, 19, 22, 0), tickets_url="https://tickets.example.com/x")
        resp = self.client.get(e.get_absolute_url())
        self.assertContains(resp, 'property="og:title" content="Afro Night"')
        self.assertContains(resp, "https://wa.me/?text=Afro%20Night")
        self.assertContains(resp, "google.com/maps/search")
        self.assertContains(resp, "tickets.example.com")

    def test_pending_is_404_but_staff_can_preview(self):
        e = make_event(status=Event.Status.PENDING)
        self.assertEqual(self.client.get(e.get_absolute_url()).status_code, 404)
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("a", "a@example.com", "pw"))
        self.assertEqual(self.client.get(e.get_absolute_url()).status_code, 200)

    def test_ics(self):
        e = make_event("Afro Night", starts_at=harare(2026, 12, 19, 22, 0))
        resp = self.client.get(reverse("events:ics", args=[e.slug]))
        body = resp.content.decode()
        self.assertEqual(resp["Content-Type"], "text/calendar; charset=utf-8")
        self.assertIn("DTSTART:20261219T200000Z", body)  # 22:00 Harare = 20:00 UTC
        self.assertIn("SUMMARY:Afro Night", body)

    def test_organiser_whatsapp_never_public(self):
        org = Organiser.objects.create(name="Promo Co", whatsapp="0771234567")
        e = make_event(organiser=org)
        resp = self.client.get(e.get_absolute_url())
        self.assertNotContains(resp, "771234567")
        api = self.client.get(reverse("events:api_events"))
        self.assertNotIn("771234567", api.content.decode())


@mock.patch("django.utils.timezone.now", lambda: NOW)
class SubmitTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.city = City.objects.create(name="Harare", slug="harare")
        self.cat = Category.objects.create(name="Music", slug="music")

    def data(self, **kw):
        d = {
            "title": "Sungura Night", "category": self.cat.pk, "date": "2026-12-23", "start_time": "20:00",
            "end_time": "02:00", "venue": "Sample Hall", "area": "Avondale", "city": self.city.pk,
            "price": "12", "organiser_name": "Promo Co", "whatsapp": "077 123 4567", "website": "",
        }
        d.update(kw)
        return d

    def test_submission_is_pending_with_poster(self):
        with override_settings(MEDIA_ROOT=self.media):
            resp = self.client.post(reverse("events:submit"), {**self.data(), "poster": jpeg()})
            self.assertRedirects(resp, reverse("events:submit_thanks"))
            e = Event.objects.get()
            self.assertEqual(e.status, Event.Status.PENDING)
            self.assertEqual(e.organiser.whatsapp, "263771234567")
            self.assertEqual(timezone.localtime(e.ends_at).day, 24)  # 02:00 = next morning
            self.assertTrue(e.poster_thumb_url.endswith("__thumb.jpg"))
            self.assertEqual(self.client.get(e.get_absolute_url()).status_code, 404)

    def test_repeat_organiser_and_venue_are_reused(self):
        self.client.post(reverse("events:submit"), self.data())
        self.client.post(reverse("events:submit"), self.data(title="Another", whatsapp="+263771234567", venue="sample hall"))
        self.assertEqual(Organiser.objects.count(), 1)
        self.assertEqual(Event.objects.values("venue").distinct().count(), 1)

    def test_past_date_rejected(self):
        resp = self.client.post(reverse("events:submit"), self.data(date="2026-12-01"))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Event.objects.exists())

    def test_honeypot(self):
        self.client.post(reverse("events:submit"), self.data(website="http://spam"))
        self.assertFalse(Event.objects.exists())

    def test_bad_whatsapp(self):
        resp = self.client.post(reverse("events:submit"), self.data(whatsapp="12"))
        self.assertContains(resp, "Enter a WhatsApp number")


@mock.patch("django.utils.timezone.now", lambda: NOW)
class ApiTests(TestCase):
    def test_api_lists_upcoming_approved(self):
        make_event("Soon", starts_at=harare(2026, 12, 19, 20, 0))
        make_event("Old", starts_at=harare(2026, 11, 1, 20, 0))
        make_event("Pending", starts_at=harare(2026, 12, 19, 20, 0), status=Event.Status.PENDING)
        data = json.loads(self.client.get(reverse("events:api_events")).content)
        self.assertEqual([r["title"] for r in data["results"]], ["Soon"])
        self.assertEqual(data["results"][0]["city"]["slug"], "harare")
        self.assertIn("starts_at", data["results"][0])


class PosterShrinkTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)

    def test_large_upload_is_shrunk_and_exif_removed(self):
        buf = BytesIO()
        exif = Image.Exif()
        exif[0x010F] = "PhoneMaker"  # Make
        Image.new("RGB", (4000, 3000), "#884422").save(buf, "JPEG", quality=100, exif=exif)
        upload = SimpleUploadedFile("IMG_1234.JPG", buf.getvalue(), content_type="image/jpeg")
        with override_settings(MEDIA_ROOT=self.media):
            e = make_event(poster=upload)
            e.refresh_from_db()
            self.assertTrue(e.poster.name.endswith(".jpg"))
            with Image.open(e.poster.path) as img:
                self.assertEqual(max(img.size), 1600)
                self.assertEqual(img.size, (1600, 1200))
                self.assertEqual(len(img.getexif()), 0)
            self.assertLess(e.poster.size, len(buf.getvalue()))

    def test_transparent_png_is_flattened(self):
        buf = BytesIO()
        Image.new("RGBA", (500, 600), (255, 0, 0, 0)).save(buf, "PNG")
        upload = SimpleUploadedFile("logo.png", buf.getvalue(), content_type="image/png")
        with override_settings(MEDIA_ROOT=self.media):
            e = make_event(poster=upload)
            with Image.open(e.poster.path) as img:
                self.assertEqual(img.mode, "RGB")
                # JPEG may shift each channel by a step or two.
                for got, want in zip(img.getpixel((10, 10)), (10, 10, 9)):
                    self.assertLessEqual(abs(got - want), 3)

    def test_small_upload_keeps_its_size(self):
        with override_settings(MEDIA_ROOT=self.media):
            e = make_event(poster=jpeg(800, 1000))
            with Image.open(e.poster.path) as img:
                self.assertEqual(img.size, (800, 1000))
