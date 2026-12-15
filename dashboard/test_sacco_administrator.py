import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.shortcuts import resolve_url
from django.test import Client, TestCase
from django.urls import reverse

from tenancy.models import Membership, Sacco

User = get_user_model()

ADMIN = Membership.Role.SACCO_ADMIN
ACTIVE = Membership.Status.ACTIVE
STRONG = "Correct-Horse-7Battery"
NEW_EMAIL = "new.admin@example.com"
PASSWORD = "Some-Pass-12345"


def make_sacco(n=1, status=Sacco.Status.ACTIVE):
    return Sacco.objects.create(
        name=f"Test Sacco {n}", short_code=f"test-sacco-{n}", status=status
    )


def add_url(sacco):
    return reverse("platform_sacco_add_administrator", args=[sacco.pk])


def form_data(**overrides):
    data = {
        "email": NEW_EMAIL,
        "full_name": "New Admin",
        "temporary_password": STRONG,
        "temporary_password_confirm": STRONG,
    }
    data.update(overrides)
    return data


class AddAdministratorViewTests(TestCase):
    def setUp(self):
        self.platform_admin = User.objects.create_superuser(
            email="root@example.com", full_name="Root Admin", password=PASSWORD
        )
        self.client.force_login(self.platform_admin)
        self.sacco = make_sacco()
        self.url = add_url(self.sacco)

    def messages_for(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    # --- access ---

    def test_anonymous_user_is_sent_to_login(self):
        response = Client().get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(resolve_url(settings.LOGIN_URL)))

    def test_sacco_user_is_refused_and_nothing_is_created(self):
        staff = User.objects.create_user(
            email="staff@example.com", full_name="Staff", password=PASSWORD
        )
        Membership.objects.create(
            user=staff, sacco=self.sacco, role=Membership.Role.MANAGER, status=ACTIVE
        )
        client = Client()
        client.force_login(staff)

        self.assertEqual(client.get(self.url).status_code, 403)
        self.assertEqual(client.post(self.url, form_data()).status_code, 403)
        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_post_without_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.platform_admin)

        response = client.post(self.url, form_data())

        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    # --- the page ---

    def test_platform_admin_sees_the_form_for_an_active_sacco(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add administrator")
        self.assertContains(response, self.sacco.name)

    def test_unknown_sacco_is_not_found(self):
        url = reverse("platform_sacco_add_administrator", args=[uuid.uuid4()])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_suspended_and_closed_saccos_are_refused(self):
        for n, status in ((2, Sacco.Status.SUSPENDED), (3, Sacco.Status.CLOSED)):
            with self.subTest(status):
                sacco = make_sacco(n, status)

                response = self.client.get(add_url(sacco))
                self.assertRedirects(
                    response, reverse("platform_sacco_list"), fetch_redirect_response=False
                )
                self.assertIn("active SACCOs", self.messages_for(response)[0])

                response = self.client.post(add_url(sacco), form_data())
                self.assertEqual(response.status_code, 302)
                self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_sacco_list_links_only_to_active_saccos(self):
        suspended = make_sacco(2, Sacco.Status.SUSPENDED)
        closed = make_sacco(3, Sacco.Status.CLOSED)

        response = self.client.get(reverse("platform_sacco_list"))

        self.assertContains(response, add_url(self.sacco))
        self.assertNotContains(response, add_url(suspended))
        self.assertNotContains(response, add_url(closed))

    # --- assigning the administrator ---

    def test_new_administrator_is_created(self):
        response = self.client.post(self.url, form_data())

        self.assertRedirects(
            response, reverse("platform_sacco_list"), fetch_redirect_response=False
        )
        user = User.objects.get(email=NEW_EMAIL)
        self.assertTrue(user.must_change_password)
        self.assertTrue(user.check_password(STRONG))
        self.assertTrue(
            Membership.objects.filter(
                user=user, sacco=self.sacco, role=ADMIN, status=ACTIVE
            ).exists()
        )

        messages = self.messages_for(response)
        self.assertEqual(len(messages), 1)
        self.assertIn(NEW_EMAIL, messages[0])
        self.assertIn("new password", messages[0])
        self.assertNotIn(STRONG, messages[0])

    def test_existing_account_is_reused_and_left_unchanged(self):
        existing = User.objects.create_user(
            email="existing@example.com", full_name="Existing User", password=PASSWORD
        )
        old_hash = existing.password

        response = self.client.post(self.url, {"email": "existing@example.com"})

        self.assertRedirects(
            response, reverse("platform_sacco_list"), fetch_redirect_response=False
        )
        existing.refresh_from_db()
        self.assertEqual(existing.password, old_hash)
        self.assertEqual(existing.full_name, "Existing User")
        self.assertFalse(existing.must_change_password)
        self.assertTrue(
            Membership.objects.filter(
                user=existing, sacco=self.sacco, role=ADMIN, status=ACTIVE
            ).exists()
        )
        self.assertIn("not changed", self.messages_for(response)[0])

    def test_new_administrator_must_change_password_at_first_sign_in(self):
        self.client.post(self.url, form_data())

        new_client = Client()
        self.assertTrue(new_client.login(email=NEW_EMAIL, password=STRONG))
        response = new_client.get("/dashboard/")

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("password_change"), response["Location"])

    def test_second_submission_is_rejected(self):
        first = self.client.post(self.url, form_data())
        second = self.client.post(self.url, form_data())

        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 200)
        self.assertContains(second, "already has an active administrator")
        self.assertEqual(
            Membership.objects.filter(sacco=self.sacco, role=ADMIN, status=ACTIVE).count(),
            1,
        )
        self.assertEqual(User.objects.count(), 2)  # root admin + the new one

    # --- rejections shown on the page ---

    def test_sacco_with_an_active_admin_is_rejected(self):
        current = User.objects.create_user(
            email="current@example.com", full_name="Current Admin", password=PASSWORD
        )
        Membership.objects.create(
            user=current, sacco=self.sacco, role=ADMIN, status=ACTIVE
        )

        response = self.client.post(self.url, form_data())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already has an active administrator")
        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_platform_administrator_email_is_rejected(self):
        response = self.client.post(self.url, {"email": "root@example.com"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Platform administrator accounts cannot")
        self.assertFalse(Membership.objects.filter(user=self.platform_admin).exists())

    def test_weak_password_is_rejected_and_not_shown_again(self):
        weak = "Abcdefg-123"  # 11 characters
        response = self.client.post(
            self.url, form_data(temporary_password=weak, temporary_password_confirm=weak)
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, weak)
        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_mismatched_confirmation_is_rejected_and_not_shown_again(self):
        response = self.client.post(
            self.url, form_data(temporary_password_confirm="Something-Else-123")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "do not match")
        self.assertNotContains(response, STRONG)
        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())