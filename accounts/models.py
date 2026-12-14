
import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class UserManager(BaseUserManager):

    def _create_user(self, email, full_name, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        if not full_name or not full_name.strip():
            raise ValueError("A full name is required.")

        email = self.normalize_email(email).strip().lower()

        user = self.model(
            email=email,
            full_name=full_name.strip(),
            **extra_fields,
        )

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_user(self, email, full_name, password=None, **extra_fields):
        if "account_type" in extra_fields:
            raise ValueError("Account type cannot be assigned through create_user.")

        if extra_fields.get("is_staff", False):
            raise ValueError("SACCO users cannot have staff access.")

        if extra_fields.get("is_superuser", False):
            raise ValueError("SACCO users cannot be superusers.")

        extra_fields["is_staff"] = False
        extra_fields["is_superuser"] = False
        extra_fields["account_type"] = self.model.AccountType.SACCO_USER

        return self._create_user(
            email, full_name, password, **extra_fields
        )

    def create_superuser(self, email, full_name, password=None, **extra_fields):
        if not password:
            raise ValueError("A platform administrator must have a password.")

        if extra_fields.get("is_staff", True) is not True:
            raise ValueError("A platform administrator must have is_staff=True.")

        if extra_fields.get("is_superuser", True) is not True:
            raise ValueError("A platform administrator must have is_superuser=True.")

        extra_fields.pop("account_type", None)
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_active"] = True
        extra_fields["account_type"] = self.model.AccountType.PLATFORM_ADMIN

        return self._create_user(
            email, full_name, password, **extra_fields
        )


class User(AbstractBaseUser, PermissionsMixin):

    class AccountType(models.TextChoices):
        PLATFORM_ADMIN = "platform_admin", "Platform Administrator"
        SACCO_USER = "sacco_user", "SACCO User"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    email = models.EmailField(max_length=254, unique=True)
    full_name = models.CharField(max_length=200)

    account_type = models.CharField(
        max_length=20,
        choices=AccountType.choices,
        default=AccountType.SACCO_USER,
    )

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    must_change_password = models.BooleanField(default=False)
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(email=Lower("email")),
                name="accounts_user_email_lowercase",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        account_type="platform_admin",
                        is_staff=True,
                        is_superuser=True,
                    )
                    |
                    Q(
                        account_type="sacco_user",
                        is_staff=False,
                        is_superuser=False,
                    )
                ),
                name="accounts_user_account_privileges_consistent",
            ),
        ]

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")

        if self.email and (
            update_fields is None or "email" in update_fields
        ):
            self.email = self.email.strip().lower()

        if self.full_name and (
            update_fields is None or "full_name" in update_fields
        ):
            self.full_name = self.full_name.strip()

        super().save(*args, **kwargs)

    def __str__(self):
        return self.email
