import uuid

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

# Name: not blank, no leading/trailing whitespace, no control characters
# (tabs, newlines). Spaces inside the name are allowed.
NAME_PATTERN = r"^[^\s](?:[^\x01-\x1f\x7f]*[^\s])?$"

# Short code: lowercase letters and digits in hyphen-separated groups,
# for example "kampala-teachers".
SHORT_CODE_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class Sacco(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    short_code = models.CharField(max_length=30)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="tenancy_sacco_name_ci_unique",
            ),
            models.UniqueConstraint(
                fields=["short_code"],
                name="tenancy_sacco_short_code_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(name__regex=NAME_PATTERN),
                name="tenancy_sacco_name_trimmed_nonblank",
            ),
            models.CheckConstraint(
                condition=models.Q(short_code__regex=SHORT_CODE_PATTERN),
                name="tenancy_sacco_short_code_format",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "suspended", "closed"]),
                name="tenancy_sacco_status_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        # Normalise on the normal path. The database constraints above are the
        # backstop for bulk_create(), QuerySet.update() and raw SQL, which
        # skip save().
        update_fields = kwargs.get("update_fields")

        if self.name and (update_fields is None or "name" in update_fields):
            self.name = self.name.strip()

        if self.short_code and (update_fields is None or "short_code" in update_fields):
            self.short_code = self.short_code.strip().lower()

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        SACCO_ADMIN = "sacco_admin", "SACCO Admin"
        MANAGER = "manager", "Manager"
        LOAN_OFFICER = "loan_officer", "Loan Officer"
        TELLER = "teller", "Teller"
        ACCOUNTANT = "accountant", "Accountant"
        AUDITOR = "auditor", "Auditor"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        TERMINATED = "terminated", "Terminated"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sacco_memberships",
    )

    sacco = models.ForeignKey(
        Sacco,
        on_delete=models.PROTECT,
        related_name="memberships",
    )

    role = models.CharField(max_length=20, choices=Role.choices)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "sacco"],
                name="tenancy_membership_user_sacco_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    role__in=[
                        "sacco_admin",
                        "manager",
                        "loan_officer",
                        "teller",
                        "accountant",
                        "auditor",
                    ]
                ),
                name="tenancy_membership_role_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["active", "suspended", "terminated"]
                ),
                name="tenancy_membership_status_valid",
            ),
            models.UniqueConstraint(
                fields=["sacco"],
                condition=models.Q(role="sacco_admin", status="active"),
                name="tenancy_membership_one_active_admin_per_sacco",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.sacco} ({self.role})"

