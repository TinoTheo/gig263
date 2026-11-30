from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from events.models import Event

from .factories import harare, make_event


class ApprovalQueueTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("trai", "t@example.com", "pw")
        self.client.force_login(self.admin)
        self.url = reverse("admin:events_event_changelist")

    def test_pending_listed_first(self):
        make_event("Approved soon", starts_at=harare(2026, 12, 5, 20, 0))
        make_event("Pending later", starts_at=harare(2026, 12, 20, 20, 0), status=Event.Status.PENDING)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        titles = [e.title for e in resp.context["cl"].result_list]
        self.assertEqual(titles, ["Pending later", "Approved soon"])
        self.assertContains(resp, "Pending (1)")

    def test_approve_action_records_who_and_when(self):
        e = make_event(status=Event.Status.PENDING)
        resp = self.client.post(self.url, {"action": "approve", "_selected_action": [e.pk]}, follow=True)
        self.assertEqual(resp.status_code, 200)
        e.refresh_from_db()
        self.assertEqual(e.status, Event.Status.APPROVED)
        self.assertEqual(e.approved_by, self.admin)
        self.assertIsNotNone(e.approved_at)

    def test_reject_action(self):
        e = make_event(status=Event.Status.PENDING)
        self.client.post(self.url, {"action": "reject", "_selected_action": [e.pk]})
        e.refresh_from_db()
        self.assertEqual(e.status, Event.Status.REJECTED)

    def test_change_page_renders(self):
        e = make_event()
        resp = self.client.get(reverse("admin:events_event_change", args=[e.pk]))
        self.assertEqual(resp.status_code, 200)

    def test_when_filter(self):
        make_event("Long ago", starts_at=harare(2020, 1, 1, 20, 0))
        make_event("Far future", starts_at=harare(2099, 1, 1, 20, 0))
        resp = self.client.get(self.url, {"when": "past"})
        self.assertEqual([e.title for e in resp.context["cl"].result_list], ["Long ago"])
        resp = self.client.get(self.url, {"when": "upcoming"})
        self.assertEqual([e.title for e in resp.context["cl"].result_list], ["Far future"])
