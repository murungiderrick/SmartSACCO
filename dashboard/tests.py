from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from tenancy.models import Membership, Sacco


class PlatformDashboardTests(TestCase):

    def create_platform_admin(self, email="admin@example.com"):
        return User.objects.create_superuser(
            email=email,
            full_name="Platform Admin",
            password="TestPassword123!",
        )

    def create_sacco_user(self, email):
        return User.objects.create_user(
            email=email,
            full_name="SACCO User",
            password="TestPassword123!",
        )

    def create_sacco(self, name, short_code, status=Sacco.Status.ACTIVE):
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

    def stats_by_label(self, response):
        return {
            stat["label"]: stat["value"]
            for stat in response.context["stats"]
        }

    # --- Access control -------------------------------------------------

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("platform_dashboard"))

        self.assertRedirects(
            response,
            reverse("login"),
            fetch_redirect_response=False,
        )

    def test_sacco_user_is_forbidden_and_sees_no_platform_data(self):
        sacco = self.create_sacco("Confidential SACCO", "confidential")
        user = self.create_sacco_user("member@example.com")
        self.create_membership(user, sacco)

        self.client.force_login(user)

        response = self.client.get(reverse("platform_dashboard"))

        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "Confidential SACCO", status_code=403)

    def test_sacco_user_with_selected_sacco_is_still_forbidden(self):
        sacco = self.create_sacco("Selected SACCO", "selected")
        user = self.create_sacco_user("selected@example.com")
        self.create_membership(user, sacco)

        self.client.force_login(user)
        self.client.get(reverse("continue_after_login"))

        response = self.client.get(reverse("platform_dashboard"))

        self.assertEqual(response.status_code, 403)

    # --- Platform administrator experience ------------------------------

    def test_platform_admin_can_open_dashboard(self):
        self.client.force_login(self.create_platform_admin())

        response = self.client.get(reverse("platform_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/platform_home.html")

    def test_platform_dashboard_shows_correct_counts(self):
        alpha = self.create_sacco("Alpha SACCO", "alpha")
        self.create_sacco("Bravo SACCO", "bravo")
        charlie = self.create_sacco(
            "Charlie SACCO", "charlie", status=Sacco.Status.SUSPENDED
        )
        self.create_sacco(
            "Delta SACCO", "delta", status=Sacco.Status.CLOSED
        )

        user_one = self.create_sacco_user("one@example.com")
        user_two = self.create_sacco_user("two@example.com")
        self.create_membership(user_one, alpha)
        self.create_membership(user_one, charlie)
        self.create_membership(user_two, alpha)

        self.client.force_login(self.create_platform_admin())

        response = self.client.get(reverse("platform_dashboard"))
        stats = self.stats_by_label(response)

        self.assertEqual(stats["Total SACCOs"], 4)
        self.assertEqual(stats["Active SACCOs"], 2)
        self.assertEqual(stats["Suspended SACCOs"], 1)
        self.assertEqual(stats["Closed SACCOs"], 1)
        self.assertEqual(stats["Total Memberships"], 3)

        self.assertContains(response, "Alpha SACCO")
        self.assertContains(response, "Delta SACCO")

    def test_platform_dashboard_with_no_saccos(self):
        self.client.force_login(self.create_platform_admin())

        response = self.client.get(reverse("platform_dashboard"))
        stats = self.stats_by_label(response)

        self.assertEqual(stats["Total SACCOs"], 0)
        self.assertEqual(stats["Total Memberships"], 0)
        self.assertContains(response, "No SACCOs have been registered yet.")

    def test_recent_registrations_are_limited_to_ten(self):
        for number in range(12):
            self.create_sacco(f"Test SACCO {number}", f"sacco-{number}")

        self.client.force_login(self.create_platform_admin())

        response = self.client.get(reverse("platform_dashboard"))

        self.assertEqual(len(response.context["recent_saccos"]), 10)

    # --- Login routing and the existing SACCO dashboard -----------------

    def test_platform_admin_login_continues_to_platform_dashboard(self):
        self.client.force_login(self.create_platform_admin())

        session = self.client.session
        session["active_sacco_id"] = "stale-value"
        session["active_membership_id"] = "stale-value"
        session.save()

        response = self.client.get(reverse("continue_after_login"))

        self.assertRedirects(
            response,
            reverse("platform_dashboard"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("active_sacco_id", self.client.session)
        self.assertNotIn("active_membership_id", self.client.session)

    def test_sacco_user_login_still_reaches_sacco_dashboard(self):
        sacco = self.create_sacco("Working SACCO", "working")
        user = self.create_sacco_user("working@example.com")
        self.create_membership(user, sacco)

        self.client.force_login(user)

        response = self.client.get(reverse("continue_after_login"))
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/home.html")

    def test_platform_admin_is_still_kept_out_of_sacco_dashboard(self):
        self.client.force_login(self.create_platform_admin())

        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("admin:index"),
            fetch_redirect_response=False,
        )