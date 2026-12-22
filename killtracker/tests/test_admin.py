from unittest.mock import patch

from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django_webtest import WebTest

from allianceauth.tests.auth_utils import AuthUtils

from killtracker.models import Tracker
from killtracker.tests.testdata.factories import EveFactionInfoFactory, TrackerFactory


class TestTrackerChangeList(TestCase):
    def test_can_open_page_normally(self):
        # given
        user = User.objects.create_superuser(
            "Bruce_Wayne", "bruce@example.com", "password"
        )
        TrackerFactory()
        self.client.force_login(user)

        # when
        add_page = self.client.get(reverse("admin:killtracker_tracker_changelist"))

        # then
        self.assertEqual(add_page.status_code, 200)

    def test_should_show_faction_and_victim_state_filters(self):
        # given
        tracker = TrackerFactory()
        faction = EveFactionInfoFactory(faction_name="Test Faction")
        tracker.exclude_attacker_factions.add(faction)
        tracker.require_attacker_factions.add(faction)
        tracker.exclude_victim_factions.add(faction)
        tracker.require_victim_factions.add(faction)
        tracker.exclude_victim_states.add(AuthUtils.get_guest_state())
        user = User.objects.create_superuser("Superman")
        self.client.force_login(user)

        # when
        response = self.client.get(reverse("admin:killtracker_tracker_changelist"))

        # then
        self.assertContains(response, "Exclude attacker factions = Test Faction")
        self.assertContains(response, "Require attacker factions = Test Faction")
        self.assertContains(response, "Exclude victim factions = Test Faction")
        self.assertContains(response, "Require victim factions = Test Faction")
        self.assertContains(response, "Exclude victim states = Guest")

    def test_should_show_zero_for_max_jumps_and_max_distance(self):
        # given
        TrackerFactory(require_max_jumps=0, require_max_distance=0)
        user = User.objects.create_superuser("Superman")
        self.client.force_login(user)

        # when
        response = self.client.get(reverse("admin:killtracker_tracker_changelist"))

        # then
        self.assertContains(response, "Require max jumps = 0")
        self.assertContains(response, "Require max distance = 0")


class TestRunTestKillmail(TestCase):
    @patch("killtracker.admin.zkb.fetch_killmail_from_api", spec=True)
    def test_should_show_killmail_id_when_loading_fails(
        self, mock_fetch_killmail_from_api
    ):
        # given
        mock_fetch_killmail_from_api.return_value = None
        tracker = TrackerFactory()
        user = User.objects.create_superuser("Superman")
        self.client.force_login(user)

        # when
        response = self.client.post(
            reverse("admin:killtracker_tracker_changelist"),
            data={
                "action": "run_test_killmail",
                ACTION_CHECKBOX_NAME: [tracker.pk],
                "apply": "1",
                "killmail_id": 123456,
            },
            follow=True,
        )

        # then
        self.assertContains(response, "Failed to load killmail with ID 123456 from ZKB")


# webtest sends no secure cookies over plain HTTP, so the CSRF check would fail
@override_settings(CSRF_COOKIE_SECURE=False)
class TestTrackerValidations(WebTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tracker = TrackerFactory()
        cls.user = User.objects.create_superuser(
            "Bruce_Wayne", "bruce@example.com", "password"
        )
        cls.url_add = reverse("admin:killtracker_tracker_add")
        cls.url_changelist = reverse("admin:killtracker_tracker_changelist")

    def setUp(self) -> None:
        Tracker.objects.all().delete()

    def _open_page(self) -> object:
        # login
        self.app.set_user(self.user)

        # user tries to add new notification rule
        add_page = self.app.get(self.url_add)
        self.assertEqual(add_page.status_code, 200)
        form = add_page.forms["tracker_form"]
        form["name"] = "Test Tracker"
        form["webhook"] = self.tracker.webhook.pk
        return form

    def test_no_errors(self):
        form = self._open_page()
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.url_changelist)
        self.assertEqual(Tracker.objects.count(), 1)

    def test_can_not_have_require_max_jumps_without_origin(self):
        form = self._open_page()
        form["require_max_jumps"] = 10
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please correct the error below", response.text)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_can_not_have_require_max_distance_without_origin(self):
        form = self._open_page()
        form["require_max_distance"] = 5
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please correct the error below", response.text)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_can_not_have_zero_max_jumps_without_origin(self):
        # given
        form = self._open_page()
        form["require_max_jumps"] = 0

        # when
        response = form.submit()

        # then
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_can_not_have_zero_max_distance_without_origin(self):
        # given
        form = self._open_page()
        form["require_max_distance"] = 0

        # when
        response = form.submit()

        # then
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_min_attackers_must_be_less_than_max_attackers(self):
        form = self._open_page()
        form["require_min_attackers"] = 10
        form["require_max_attackers"] = 5
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please correct the error below", response.text)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_can_not_exclude_all_space_types(self):
        form = self._open_page()
        form["exclude_high_sec"] = True
        form["exclude_low_sec"] = True
        form["exclude_null_sec"] = True
        form["exclude_w_space"] = True
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please correct the error below", response.text)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_can_both_exclude_and_require_npc_kills(self):
        form = self._open_page()
        form["exclude_npc_kills"] = True
        form["require_npc_kills"] = True
        response = form.submit()

        # assert results
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please correct the error below", response.text)
        self.assertEqual(Tracker.objects.count(), 0)

    def test_should_add_new_tracker(self):
        # given
        self.client.force_login(self.user)
        data = {
            "name": "Dummy",
            "webhook": self.tracker.webhook.pk,
            "_save": "Save",
            "is_enabled": "on",
            "color": "#000000",
            "ping_type": "PN",
            "is_posting_name": "on",
        }

        # when
        response = self.client.post(self.url_add, data=data)

        # then
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.url_changelist)
        self.assertTrue(Tracker.objects.filter(name="Dummy").exists())
