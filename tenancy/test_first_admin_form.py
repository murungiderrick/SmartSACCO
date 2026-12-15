from django.contrib.auth import get_user_model
from django.test import TestCase

from tenancy.forms import FirstSaccoAdminForm

STRONG_PASSWORD = "Correct-Horse-7Battery"


def build_form(**overrides):
    data = {
        "email": "new.admin@example.com",
        "full_name": "New Admin",
        "temporary_password": STRONG_PASSWORD,
        "temporary_password_confirm": STRONG_PASSWORD,
    }
    data.update(overrides)
    return FirstSaccoAdminForm(data)


class FirstSaccoAdminFormTests(TestCase):
    def test_valid_new_account(self):
        form = build_form()
        self.assertTrue(form.is_valid(), form.errors)
        self.assertFalse(form.existing_account)
        self.assertEqual(form.cleaned_data["email"], "new.admin@example.com")
        self.assertEqual(form.cleaned_data["full_name"], "New Admin")

    def test_email_is_lowercased(self):
        form = build_form(email="New.Admin@Example.COM")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["email"], "new.admin@example.com")

    def test_invalid_email_rejected(self):
        form = build_form(email="not-an-email")
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_new_account_requires_full_name(self):
        form = build_form(full_name="   ")
        self.assertFalse(form.is_valid())
        self.assertIn("full_name", form.errors)

    def test_new_account_requires_password(self):
        form = build_form(temporary_password="", temporary_password_confirm="")
        self.assertFalse(form.is_valid())
        self.assertIn("temporary_password", form.errors)

    def test_mismatched_confirmation_rejected(self):
        form = build_form(temporary_password_confirm="Something-Else-123")
        self.assertFalse(form.is_valid())
        self.assertIn("temporary_password_confirm", form.errors)

    def test_password_shorter_than_12_rejected(self):
        short = "Abcdefg-123"
        self.assertEqual(len(short), 11)
        form = build_form(temporary_password=short, temporary_password_confirm=short)
        self.assertFalse(form.is_valid())
        self.assertIn("temporary_password", form.errors)

    def test_numeric_only_password_rejected_by_django_validators(self):
        weak = "739204518362"
        form = build_form(temporary_password=weak, temporary_password_confirm=weak)
        self.assertFalse(form.is_valid())
        self.assertIn("temporary_password", form.errors)

    def test_existing_account_needs_no_name_or_password(self):
        get_user_model().objects.create_user(
            email="existing@example.com",
            full_name="Existing User",
            password="Some-Pass-12345",
        )
        form = FirstSaccoAdminForm({"email": "Existing@Example.com"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertTrue(form.existing_account)
        self.assertEqual(form.cleaned_data["email"], "existing@example.com")

    def test_form_does_not_create_users(self):
        user_model = get_user_model()
        before = user_model.objects.count()
        form = build_form()
        form.is_valid()
        self.assertEqual(user_model.objects.count(), before)