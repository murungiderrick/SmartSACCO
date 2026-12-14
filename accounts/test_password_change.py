from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from tenancy.models import Membership, Sacco

TEMP_PASSWORD = "TemporaryPass123!"
NEW_PASSWORD = "Brand-New-Passw0rd-77!"


class PasswordTestCase(TestCase):
    """Shared helpers. Contains no tests of its own."""

    def create_member(self, email="member@example.com", must_change=True):
        user = User.objects.create_user(
            email=email,
            full_name="SACCO User",
            password=TEMP_PASSWORD,
            must_change_password=must_change,
        )
        sacco, _ = Sacco.objects.get_or_create(
            short_code="test",
            defaults={"name": "Test SACCO"},
        )
        Membership.objects.create(
            user=user,
            sacco=sacco,
            role=Membership.Role.TELLER,
            status=Membership.Status.ACTIVE,
        )
        return user

    def create_platform_admin(self, must_change=True):
        return User.objects.create_superuser(
            email="admin@example.com",
            full_name="Platform Admin",
            password=TEMP_PASSWORD,
            must_change_password=must_change,
        )

    def post_change(self, old=TEMP_PASSWORD, new=NEW_PASSWORD, confirm=None):
        return self.client.post(
            reverse("password_change"),
            {
                "old_password": old,
                "new_password1": new,
                "new_password2": new if confirm is None else confirm,
            },
        )

    def assertPasswordUnchanged(self, user):
        user.refresh_from_db()
        self.assertTrue(user.check_password(TEMP_PASSWORD))
        self.assertFalse(user.check_password(NEW_PASSWORD))


class MustChangePasswordEnforcementTests(PasswordTestCase):

    def assertForcedToChangePassword(self, response):
        self.assertRedirects(
            response,
            reverse("password_change"),
            fetch_redirect_response=False,
        )

    def test_flagged_member_is_redirected_from_every_protected_page(self):
        self.client.force_login(self.create_member())

        checks = [
            ("get", reverse("home")),
            ("get", reverse("dashboard")),
            ("get", reverse("continue_after_login")),
            ("post", reverse("select_sacco")),
            ("get", reverse("login")),
            ("get", reverse("platform_dashboard")),
            ("get", reverse("platform_sacco_list")),
            ("get", reverse("platform_sacco_register")),
            ("get", reverse("admin:index")),
        ]

        for method, url in checks:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url)
                self.assertForcedToChangePassword(response)

    def test_flagged_platform_admin_is_also_forced(self):
        self.client.force_login(self.create_platform_admin())

        for url in [
            reverse("platform_dashboard"),
            reverse("platform_sacco_list"),
            reverse("admin:index"),
        ]:
            with self.subTest(url=url):
                self.assertForcedToChangePassword(self.client.get(url))

    def test_lookalike_path_is_not_exempt(self):
        self.client.force_login(self.create_member())

        response = self.client.get(
            reverse("password_change") + "extra-segment"
        )

        self.assertForcedToChangePassword(response)

    def test_change_password_page_is_reachable_while_flagged(self):
        self.client.force_login(self.create_member())

        response = self.client.get(reverse("password_change"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/change_password.html")

    def test_logout_is_allowed_while_flagged(self):
        self.client.force_login(self.create_member())

        response = self.client.post(reverse("logout"))

        self.assertRedirects(
            response,
            reverse("login"),
            fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_logout_is_allowed_while_flagged(self):
        self.client.force_login(self.create_platform_admin())

        response = self.client.post(reverse("admin:logout"))

        self.assertNotEqual(
            response.headers.get("Location", ""),
            reverse("password_change"),
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_anonymous_users_are_not_affected(self):
        login_page = self.client.get(reverse("login"))
        self.assertEqual(login_page.status_code, 200)

        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(
            response,
            reverse("login"),
            fetch_redirect_response=False,
        )

    def test_users_without_the_flag_are_not_affected(self):
        user = self.create_member(must_change=False)
        self.client.force_login(user)

        self.client.get(reverse("continue_after_login"))
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/home.html")

    def test_password_change_page_requires_login(self):
        response = self.client.get(reverse("password_change"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('password_change')}",
            fetch_redirect_response=False,
        )


class PasswordChangeFlowTests(PasswordTestCase):

    def test_successful_change_clears_flag_and_keeps_user_signed_in(self):
        user = self.create_member()
        self.client.force_login(user)

        response = self.post_change()

        self.assertRedirects(
            response,
            reverse("continue_after_login"),
            fetch_redirect_response=False,
        )

        user.refresh_from_db()
        self.assertFalse(user.must_change_password)
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertFalse(user.check_password(TEMP_PASSWORD))

        # Still signed in, and now free to use the application.
        response = self.client.get(reverse("continue_after_login"))
        self.assertRedirects(
            response,
            reverse("dashboard"),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_wrong_current_password_is_rejected(self):
        user = self.create_member()
        self.client.force_login(user)

        response = self.post_change(old="not-the-password")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "old password was entered incorrectly")
        self.assertPasswordUnchanged(user)
        self.assertTrue(user.must_change_password)

    def test_reusing_the_temporary_password_is_rejected(self):
        user = self.create_member()
        self.client.force_login(user)

        response = self.post_change(new=TEMP_PASSWORD)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "different from your current one")
        user.refresh_from_db()
        self.assertTrue(user.must_change_password)
        self.assertTrue(user.check_password(TEMP_PASSWORD))

    def test_weak_password_is_rejected(self):
        user = self.create_member()
        self.client.force_login(user)

        response = self.post_change(new="12345678")

        self.assertEqual(response.status_code, 200)
        self.assertPasswordUnchanged(user)
        self.assertTrue(user.must_change_password)

    def test_mismatched_confirmation_is_rejected(self):
        user = self.create_member()
        self.client.force_login(user)

        response = self.post_change(confirm="Different-Passw0rd-88!")

        self.assertEqual(response.status_code, 200)
        self.assertPasswordUnchanged(user)
        self.assertTrue(user.must_change_password)

    def test_page_wording_depends_on_the_flag(self):
        flagged = self.create_member("flagged@example.com", must_change=True)
        self.client.force_login(flagged)
        response = self.client.get(reverse("password_change"))
        self.assertContains(response, "temporary password")

        self.client.logout()

        normal = self.create_member("normal@example.com", must_change=False)
        self.client.force_login(normal)
        response = self.client.get(reverse("password_change"))
        self.assertContains(response, "Enter your current password")

    def test_voluntary_password_change_works_without_the_flag(self):
        user = self.create_member(must_change=False)
        self.client.force_login(user)

        response = self.post_change()

        self.assertRedirects(
            response,
            reverse("continue_after_login"),
            fetch_redirect_response=False,
        )
        user.refresh_from_db()
        self.assertFalse(user.must_change_password)
        self.assertTrue(user.check_password(NEW_PASSWORD))