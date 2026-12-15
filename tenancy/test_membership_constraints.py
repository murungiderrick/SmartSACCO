import importlib
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from tenancy.models import Membership, Sacco

ADMIN = Membership.Role.SACCO_ADMIN
ACTIVE = Membership.Status.ACTIVE
SUSPENDED = Membership.Status.SUSPENDED
TERMINATED = Membership.Status.TERMINATED


def make_user(n):
    return get_user_model().objects.create_user(
        email=f"user{n}@example.com",
        full_name=f"User {n}",
        password="Some-Pass-12345",
    )


def make_sacco(n):
    return Sacco.objects.create(name=f"Test Sacco {n}", short_code=f"test-sacco-{n}")


def make_membership(user, sacco, role=ADMIN, status=ACTIVE):
    return Membership.objects.create(user=user, sacco=sacco, role=role, status=status)


class OneActiveAdminConstraintTests(TestCase):
    def test_second_active_admin_in_same_sacco_is_rejected(self):
        sacco = make_sacco(1)
        make_membership(make_user(1), sacco)

        with self.assertRaises(IntegrityError), transaction.atomic():
            make_membership(make_user(2), sacco)

    def test_other_roles_are_not_limited(self):
        sacco = make_sacco(1)
        make_membership(make_user(1), sacco)
        make_membership(make_user(2), sacco, role=Membership.Role.MANAGER)
        make_membership(make_user(3), sacco, role=Membership.Role.TELLER)
        self.assertEqual(Membership.objects.filter(sacco=sacco).count(), 3)

    def test_different_saccos_each_have_their_own_admin(self):
        user = make_user(1)
        make_membership(user, make_sacco(1))
        make_membership(user, make_sacco(2))
        self.assertEqual(Membership.objects.filter(role=ADMIN, status=ACTIVE).count(), 2)

    def test_inactive_admins_do_not_block_a_new_admin(self):
        sacco = make_sacco(1)
        make_membership(make_user(1), sacco, status=SUSPENDED)
        make_membership(make_user(2), sacco, status=TERMINATED)
        make_membership(make_user(3), sacco)
        self.assertEqual(
            Membership.objects.filter(sacco=sacco, role=ADMIN, status=ACTIVE).count(), 1
        )

    def test_handover_must_suspend_the_old_admin_first(self):
        sacco = make_sacco(1)
        old = make_membership(make_user(1), sacco)
        new = make_membership(make_user(2), sacco, status=SUSPENDED)

        new.status = ACTIVE
        with self.assertRaises(IntegrityError), transaction.atomic():
            new.save()

        old.status = SUSPENDED
        old.save()
        new.refresh_from_db()
        new.status = ACTIVE
        new.save()

        active = Membership.objects.filter(sacco=sacco, role=ADMIN, status=ACTIVE)
        self.assertEqual([m.pk for m in active], [new.pk])

    def test_database_blocks_queryset_update_that_skips_save(self):
        sacco = make_sacco(1)
        make_membership(make_user(1), sacco)
        other = make_membership(make_user(2), sacco, status=SUSPENDED)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.filter(pk=other.pk).update(status=ACTIVE)

    def test_promoting_another_member_to_admin_is_blocked(self):
        sacco = make_sacco(1)
        make_membership(make_user(1), sacco)
        manager = make_membership(make_user(2), sacco, role=Membership.Role.MANAGER)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.filter(pk=manager.pk).update(role=ADMIN)


class DuplicateCheckTests(TestCase):
    def setUp(self):
        module = importlib.import_module(
            "tenancy.migrations.0004_membership_one_active_admin_per_sacco"
        )
        self.check = module.refuse_if_duplicate_active_admins

    def test_passes_on_clean_data(self):
        from django.apps import apps

        make_membership(make_user(1), make_sacco(1))
        self.check(apps, None)  # must not raise

    def test_refuses_when_duplicates_exist(self):
        # The new constraint makes real duplicates impossible, so the
        # refusing branch is exercised with a stand-in model.
        membership = mock.MagicMock()
        (
            membership.objects.filter.return_value.values.return_value
            .annotate.return_value.filter.return_value
        ) = [{"sacco_id": "abc-123"}]
        fake_apps = mock.MagicMock()
        fake_apps.get_model.return_value = membership

        with self.assertRaises(RuntimeError) as context:
            self.check(fake_apps, None)

        self.assertIn("abc-123", str(context.exception))