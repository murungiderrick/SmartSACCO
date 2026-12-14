
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from tenancy.models import Membership, Sacco


class SaccoAuthorizationTests(TestCase):

    def create_user(self, email):
        return User.objects.create_user(
            email=email,
            full_name="Test User",
            password="TestPassword123!",
        )

    def create_sacco(self, name, short_code):
        return Sacco.objects.create(
            name=name,
            short_code=short_code,
        )

    def create_membership(self, user, sacco):
        return Membership.objects.create(
            user=user,
            sacco=sacco,
            role=Membership.Role.TELLER,
            status=Membership.Status.ACTIVE,
        )

    def test_single_membership_automatically_selects_sacco(self):
        user = self.create_user("single@example.com")
        sacco = self.create_sacco("Single Test SACCO", "single-test")
        membership = self.create_membership(user, sacco)

        self.client.force_login(user)

        response = self.client.get(reverse("continue_after_login"))

        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )

        self.assertEqual(
            self.client.session["active_sacco_id"],
            str(sacco.id),
        )

        self.assertEqual(
            self.client.session["active_membership_id"],
            str(membership.id),
        )

    def test_multiple_memberships_require_selection(self):
        user = self.create_user("multiple@example.com")

        sacco_one = self.create_sacco("First Test SACCO", "first-test")
        sacco_two = self.create_sacco("Second Test SACCO", "second-test")

        self.create_membership(user, sacco_one)
        self.create_membership(user, sacco_two)

        self.client.force_login(user)

        response = self.client.get(reverse("continue_after_login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "First Test SACCO")
        self.assertContains(response, "Second Test SACCO")

    def test_user_without_membership_is_denied(self):
        user = self.create_user("none@example.com")

        self.client.force_login(user)

        response = self.client.get(reverse("continue_after_login"))

        self.assertEqual(response.status_code, 403)

    def test_suspended_membership_does_not_grant_access(self):
        user = self.create_user("suspended@example.com")
        sacco = self.create_sacco("Suspended Test SACCO", "suspended-test")

        Membership.objects.create(
            user=user,
            sacco=sacco,
            role=Membership.Role.TELLER,
            status=Membership.Status.SUSPENDED,
        )

        self.client.force_login(user)

        response = self.client.get(reverse("continue_after_login"))

        self.assertEqual(response.status_code, 403)

    def test_user_cannot_select_another_users_membership(self):
        user_one = self.create_user("owner@example.com")
        user_two = self.create_user("attacker@example.com")

        sacco = self.create_sacco("Protected Test SACCO", "protected-test")
        membership = self.create_membership(user_one, sacco)

        self.client.force_login(user_two)

        response = self.client.post(
            reverse("select_sacco"),
            {"membership_id": str(membership.id)},
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotIn("active_sacco_id", self.client.session)
