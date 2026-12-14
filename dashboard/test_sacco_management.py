import uuid
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import User
from tenancy.forms import SaccoRegistrationForm
from tenancy.models import Membership, Sacco


class PlatformSaccoTestCase(TestCase):
    """Shared helpers. Contains no tests of its own."""

    def create_platform_admin(self):
        return User.objects.create_superuser(
            email="admin@example.com",
            full_name="Platform Admin",
            password="TestPassword123!",
        )

    def create_sacco_user(self, email="member@example.com"):
        return User.objects.create_user(
            email=email,
            full_name="SACCO User",
            password="TestPassword123!",
        )

    def create_sacco(
        self,
        name="Alpha SACCO",
        short_code="alpha",
        status=Sacco.Status.ACTIVE,
    ):
        return Sacco.objects.create(
            name=name,
            short_code=short_code,
            status=status,
        )

    def create_membership(self, user, sacco):
        return Membership.objects.create(
            user=user,
            sacco=sacco,
            role=Membership.Role.TELLER,
            status=Membership.Status.ACTIVE,
        )

    def login_as_platform_admin(self):
        self.client.force_login(self.create_platform_admin())

    def status_url(self, sacco):
        return reverse("platform_sacco_status", args=[sacco.id])

    def change_status(self, sacco, action):
        return self.client.post(
            self.status_url(sacco),
            {"action": action},
            follow=True,
        )


class PlatformSaccoAccessTests(PlatformSaccoTestCase):

    def test_anonymous_users_are_sent_to_login(self):
        sacco = self.create_sacco()

        checks = [
            ("get", reverse("platform_sacco_list"), {}),
            ("get", reverse("platform_sacco_register"), {}),
            (
                "post",
                reverse("platform_sacco_register"),
                {"name": "Intruder SACCO", "short_code": "intruder"},
            ),
            ("post", self.status_url(sacco), {"action": "close"}),
        ]

        for method, url, data in checks:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data)
                self.assertRedirects(
                    response,
                    reverse("login"),
                    fetch_redirect_response=False,
                )

        self.assertEqual(Sacco.objects.count(), 1)
        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)

    def test_sacco_users_are_forbidden_everywhere(self):
        sacco = self.create_sacco()
        user = self.create_sacco_user()
        self.create_membership(user, sacco)
        self.client.force_login(user)
        self.client.get(reverse("continue_after_login"))

        checks = [
            ("get", reverse("platform_sacco_list"), {}),
            ("get", reverse("platform_sacco_register"), {}),
            (
                "post",
                reverse("platform_sacco_register"),
                {"name": "Intruder SACCO", "short_code": "intruder"},
            ),
            ("post", self.status_url(sacco), {"action": "close"}),
        ]

        for method, url, data in checks:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data)
                self.assertEqual(response.status_code, 403)

        self.assertEqual(Sacco.objects.count(), 1)
        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)


class PlatformSaccoRegistrationTests(PlatformSaccoTestCase):

    def setUp(self):
        self.login_as_platform_admin()

    def test_register_page_opens(self):
        response = self.client.get(reverse("platform_sacco_register"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "dashboard/platform_sacco_register.html"
        )

    def test_valid_registration_creates_an_active_sacco(self):
        response = self.client.post(
            reverse("platform_sacco_register"),
            {"name": "  New Test SACCO  ", "short_code": "New-Test"},
            follow=True,
        )

        self.assertRedirects(response, reverse("platform_sacco_list"))
        self.assertContains(response, "was registered and is now active")

        sacco = Sacco.objects.get()
        self.assertEqual(sacco.name, "New Test SACCO")
        self.assertEqual(sacco.short_code, "new-test")
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)

    def test_duplicate_name_is_rejected_ignoring_case(self):
        self.create_sacco("Alpha SACCO", "alpha")

        response = self.client.post(
            reverse("platform_sacco_register"),
            {"name": "ALPHA sacco", "short_code": "alpha-two"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A SACCO with this name already exists.")
        self.assertEqual(Sacco.objects.count(), 1)

    def test_duplicate_short_code_is_rejected(self):
        self.create_sacco("Alpha SACCO", "alpha")

        response = self.client.post(
            reverse("platform_sacco_register"),
            {"name": "Bravo SACCO", "short_code": "alpha"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "A SACCO with this short code already exists."
        )
        self.assertEqual(Sacco.objects.count(), 1)

    def test_invalid_short_code_is_rejected(self):
        for bad_code in ["bad_code", "-leading", "trailing-", "double--hyphen"]:
            with self.subTest(short_code=bad_code):
                response = self.client.post(
                    reverse("platform_sacco_register"),
                    {"name": "Bravo SACCO", "short_code": bad_code},
                )

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response, "Use lowercase letters and digits"
                )

        self.assertEqual(Sacco.objects.count(), 0)

    def test_blank_name_is_rejected(self):
        response = self.client.post(
            reverse("platform_sacco_register"),
            {"name": "   ", "short_code": "blank-test"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertEqual(Sacco.objects.count(), 0)

    def test_database_constraint_is_the_final_safeguard(self):
        self.create_sacco("Alpha SACCO", "alpha")

        # Switch off the form's own duplicate checks to prove that the
        # database still refuses the duplicate, as in a double submission.
        with patch.object(
            SaccoRegistrationForm,
            "clean_name",
            lambda self: self.cleaned_data["name"],
        ), patch.object(
            SaccoRegistrationForm,
            "clean_short_code",
            lambda self: self.cleaned_data["short_code"].lower(),
        ):
            response = self.client.post(
                reverse("platform_sacco_register"),
                {"name": "ALPHA SACCO", "short_code": "alpha-two"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "could not be registered")
        self.assertEqual(Sacco.objects.count(), 1)


class PlatformSaccoListTests(PlatformSaccoTestCase):

    def setUp(self):
        self.login_as_platform_admin()

    def test_list_shows_every_sacco_with_membership_counts(self):
        alpha = self.create_sacco("Alpha SACCO", "alpha")
        self.create_sacco(
            "Bravo SACCO", "bravo", status=Sacco.Status.SUSPENDED
        )
        self.create_sacco(
            "Charlie SACCO", "charlie", status=Sacco.Status.CLOSED
        )

        self.create_membership(self.create_sacco_user("one@example.com"), alpha)
        self.create_membership(self.create_sacco_user("two@example.com"), alpha)

        response = self.client.get(reverse("platform_sacco_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/platform_saccos.html")

        counts = {
            sacco.name: sacco.membership_count
            for sacco in response.context["saccos"]
        }
        self.assertEqual(
            counts,
            {"Alpha SACCO": 2, "Bravo SACCO": 0, "Charlie SACCO": 0},
        )
        self.assertContains(response, "No actions available")

    def test_empty_list_shows_a_message(self):
        response = self.client.get(reverse("platform_sacco_list"))

        self.assertContains(response, "No SACCOs have been registered yet.")


class PlatformSaccoStatusTests(PlatformSaccoTestCase):

    def setUp(self):
        self.login_as_platform_admin()

    def test_suspend_an_active_sacco(self):
        sacco = self.create_sacco()

        response = self.change_status(sacco, "suspend")

        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.SUSPENDED)
        self.assertContains(response, "was suspended")

    def test_reactivate_a_suspended_sacco(self):
        sacco = self.create_sacco(status=Sacco.Status.SUSPENDED)

        response = self.change_status(sacco, "reactivate")

        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)
        self.assertContains(response, "was reactivated")

    def test_close_an_active_sacco(self):
        sacco = self.create_sacco()

        response = self.change_status(sacco, "close")

        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.CLOSED)
        self.assertContains(response, "was closed")

    def test_close_a_suspended_sacco(self):
        sacco = self.create_sacco(status=Sacco.Status.SUSPENDED)

        self.change_status(sacco, "close")

        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.CLOSED)

    def test_closed_sacco_is_final(self):
        sacco = self.create_sacco(status=Sacco.Status.CLOSED)

        for action in ["suspend", "reactivate", "close"]:
            with self.subTest(action=action):
                response = self.change_status(sacco, action)

                sacco.refresh_from_db()
                self.assertEqual(sacco.status, Sacco.Status.CLOSED)
                self.assertContains(response, "cannot be changed that way")

    def test_invalid_transitions_are_rejected(self):
        active = self.create_sacco("Alpha SACCO", "alpha")
        suspended = self.create_sacco(
            "Bravo SACCO", "bravo", status=Sacco.Status.SUSPENDED
        )

        response = self.change_status(active, "reactivate")
        self.assertContains(response, "cannot be changed that way")
        active.refresh_from_db()
        self.assertEqual(active.status, Sacco.Status.ACTIVE)

        response = self.change_status(suspended, "suspend")
        self.assertContains(response, "cannot be changed that way")
        suspended.refresh_from_db()
        self.assertEqual(suspended.status, Sacco.Status.SUSPENDED)

    def test_unknown_action_is_rejected(self):
        sacco = self.create_sacco()

        response = self.change_status(sacco, "delete")

        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)
        self.assertContains(response, "Unknown action.")

    def test_status_change_requires_post(self):
        sacco = self.create_sacco()

        response = self.client.get(self.status_url(sacco))

        self.assertEqual(response.status_code, 405)
        sacco.refresh_from_db()
        self.assertEqual(sacco.status, Sacco.Status.ACTIVE)

    def test_unknown_sacco_returns_404(self):
        response = self.client.post(
            reverse("platform_sacco_status", args=[uuid.uuid4()]),
            {"action": "suspend"},
        )

        self.assertEqual(response.status_code, 404)

    def test_suspension_removes_member_access_and_reactivation_restores_it(self):
        sacco = self.create_sacco()
        member = self.create_sacco_user()
        self.create_membership(member, sacco)

        member_client = Client()
        member_client.force_login(member)
        member_client.get(reverse("continue_after_login"))
        self.assertEqual(member_client.get(reverse("dashboard")).status_code, 200)

        self.change_status(sacco, "suspend")

        response = member_client.get(reverse("dashboard"))
        self.assertRedirects(
            response,
            reverse("continue_after_login"),
            fetch_redirect_response=False,
        )
        self.assertEqual(
            member_client.get(reverse("continue_after_login")).status_code,
            403,
        )

        self.change_status(sacco, "reactivate")

        member_client.get(reverse("continue_after_login"))
        self.assertEqual(member_client.get(reverse("dashboard")).status_code, 200)