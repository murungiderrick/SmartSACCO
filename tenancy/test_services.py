import uuid
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from tenancy.models import Membership, Sacco
from tenancy.services import AdministratorAssignmentError, assign_first_administrator

User = get_user_model()

ADMIN = Membership.Role.SACCO_ADMIN
ACTIVE = Membership.Status.ACTIVE
SUSPENDED = Membership.Status.SUSPENDED
TERMINATED = Membership.Status.TERMINATED

STRONG = "Correct-Horse-7Battery"
NEW_EMAIL = "new.admin@example.com"


def make_sacco(n=1, status=Sacco.Status.ACTIVE):
    return Sacco.objects.create(
        name=f"Test Sacco {n}", short_code=f"test-sacco-{n}", status=status
    )


def make_user(email="existing@example.com", full_name="Existing User", **extra):
    return User.objects.create_user(
        email=email, full_name=full_name, password="Some-Pass-12345", **extra
    )


def assign(sacco, email=NEW_EMAIL, full_name="New Admin", password=STRONG):
    return assign_first_administrator(
        sacco_id=sacco.pk,
        email=email,
        full_name=full_name,
        temporary_password=password,
    )


class AssignFirstAdministratorTests(TestCase):
    def test_new_account_is_created_with_a_hashed_temporary_password(self):
        sacco = make_sacco()
        user, created = assign(sacco)

        self.assertTrue(created)
        user.refresh_from_db()
        self.assertEqual(user.email, NEW_EMAIL)
        self.assertEqual(user.full_name, "New Admin")
        self.assertEqual(user.account_type, User.AccountType.SACCO_USER)
        self.assertTrue(user.must_change_password)
        self.assertNotEqual(user.password, STRONG)
        self.assertTrue(user.check_password(STRONG))

        membership = Membership.objects.get(user=user, sacco=sacco)
        self.assertEqual(membership.role, ADMIN)
        self.assertEqual(membership.status, ACTIVE)

    def test_existing_account_is_reused_and_left_unchanged(self):
        sacco = make_sacco()
        existing = make_user()
        old_hash = existing.password

        user, created = assign(
            sacco,
            email="existing@example.com",
            full_name="Someone Else",
            password="Totally-Different-99",
        )

        self.assertFalse(created)
        existing.refresh_from_db()
        self.assertEqual(existing.password, old_hash)
        self.assertEqual(existing.full_name, "Existing User")
        self.assertFalse(existing.must_change_password)
        self.assertTrue(
            Membership.objects.filter(
                user=existing, sacco=sacco, role=ADMIN, status=ACTIVE
            ).exists()
        )

    def test_email_matching_ignores_case(self):
        sacco = make_sacco()
        make_user(email="existing@example.com")

        user, created = assign(sacco, email="Existing@EXAMPLE.com")

        self.assertFalse(created)
        self.assertEqual(User.objects.count(), 1)

    def test_platform_administrator_is_rejected(self):
        sacco = make_sacco()
        admin = User.objects.create_superuser(
            email="root@example.com", full_name="Root", password="Some-Pass-12345"
        )

        with self.assertRaisesMessage(AdministratorAssignmentError, "Platform administrator"):
            assign(sacco, email="root@example.com")

        self.assertFalse(Membership.objects.filter(user=admin).exists())

    def test_inactive_account_is_rejected(self):
        sacco = make_sacco()
        user = make_user()
        user.is_active = False
        user.save()

        with self.assertRaisesMessage(AdministratorAssignmentError, "inactive"):
            assign(sacco, email="existing@example.com")

        self.assertFalse(Membership.objects.filter(user=user).exists())

    def test_any_existing_membership_in_this_sacco_is_rejected(self):
        cases = [
            ("active manager", Membership.Role.MANAGER, ACTIVE),
            ("terminated admin", ADMIN, TERMINATED),
            ("suspended teller", Membership.Role.TELLER, SUSPENDED),
        ]

        for index, (label, role, status) in enumerate(cases, start=1):
            with self.subTest(label):
                sacco = make_sacco(index)
                user = make_user(email=f"member{index}@example.com")
                Membership.objects.create(
                    user=user, sacco=sacco, role=role, status=status
                )

                with self.assertRaisesMessage(
                    AdministratorAssignmentError, "already has a membership"
                ):
                    assign(sacco, email=user.email)

                self.assertEqual(Membership.objects.filter(sacco=sacco).count(), 1)

    def test_suspended_sacco_is_rejected(self):
        sacco = make_sacco(status=Sacco.Status.SUSPENDED)

        with self.assertRaisesMessage(AdministratorAssignmentError, "no longer active"):
            assign(sacco)

        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_closed_sacco_is_rejected(self):
        sacco = make_sacco(status=Sacco.Status.CLOSED)

        with self.assertRaisesMessage(AdministratorAssignmentError, "no longer active"):
            assign(sacco)

        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_sacco_with_an_active_admin_is_rejected(self):
        sacco = make_sacco()
        Membership.objects.create(
            user=make_user(), sacco=sacco, role=ADMIN, status=ACTIVE
        )

        with self.assertRaisesMessage(
            AdministratorAssignmentError, "already has an active administrator"
        ):
            assign(sacco)

        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_suspended_previous_admin_does_not_block_a_new_one(self):
        sacco = make_sacco()
        Membership.objects.create(
            user=make_user(email="old@example.com"),
            sacco=sacco,
            role=ADMIN,
            status=SUSPENDED,
        )

        user, created = assign(sacco)

        self.assertTrue(created)
        active = Membership.objects.filter(sacco=sacco, role=ADMIN, status=ACTIVE)
        self.assertEqual([m.user_id for m in active], [user.pk])

    def test_unknown_sacco_is_rejected(self):
        with self.assertRaisesMessage(AdministratorAssignmentError, "does not exist"):
            assign_first_administrator(
                sacco_id=uuid.uuid4(),
                email=NEW_EMAIL,
                full_name="New Admin",
                temporary_password=STRONG,
            )

    def test_new_account_needs_a_name_and_a_password(self):
        sacco = make_sacco()

        for kwargs in ({"full_name": ""}, {"password": ""}):
            with self.subTest(kwargs):
                with self.assertRaisesMessage(
                    AdministratorAssignmentError, "Enter a full name"
                ):
                    assign(sacco, **kwargs)

        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())

    def test_failed_membership_creation_leaves_no_user_behind(self):
        sacco = make_sacco()

        with mock.patch.object(
            Membership.objects, "create", side_effect=IntegrityError("boom")
        ):
            with self.assertRaises(AdministratorAssignmentError):
                assign(sacco)

        self.assertFalse(User.objects.filter(email=NEW_EMAIL).exists())
        self.assertEqual(Membership.objects.count(), 0)

    def test_constraint_failure_is_logged_without_sensitive_data(self):
        sacco = make_sacco()
        error = IntegrityError(f"duplicate key value for {NEW_EMAIL}")

        with self.assertLogs("tenancy.services", level="WARNING") as logs:
            with mock.patch.object(Membership.objects, "create", side_effect=error):
                with self.assertRaises(AdministratorAssignmentError):
                    assign(sacco)

        output = " ".join(logs.output)
        self.assertIn(str(sacco.pk), output)
        self.assertNotIn(NEW_EMAIL, output)
        self.assertNotIn("New Admin", output)
        self.assertNotIn(STRONG, output)