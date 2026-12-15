import logging

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from tenancy.models import Membership, Sacco

logger = logging.getLogger(__name__)


class AdministratorAssignmentError(Exception):
    """A rule stopped the assignment. The message is safe to show."""


def _constraint_name(error):
    diag = getattr(error.__cause__, "diag", None)
    return getattr(diag, "constraint_name", None) or "unknown"


def assign_first_administrator(*, sacco_id, email, full_name, temporary_password):
    """Make a user the administrator of a SACCO. Returns (user, created).

    Everything happens in one transaction. Lock order: SACCO row first,
    then the existing user row (if any).
    """
    user_model = get_user_model()
    email = user_model.objects.normalize_email(email).strip().lower()

    try:
        with transaction.atomic():
            try:
                sacco = Sacco.objects.select_for_update().get(pk=sacco_id)
            except Sacco.DoesNotExist:
                raise AdministratorAssignmentError("This SACCO does not exist.")

            if sacco.status != Sacco.Status.ACTIVE:
                raise AdministratorAssignmentError("This SACCO is no longer active.")

            if Membership.objects.filter(
                sacco=sacco,
                role=Membership.Role.SACCO_ADMIN,
                status=Membership.Status.ACTIVE,
            ).exists():
                raise AdministratorAssignmentError(
                    "This SACCO already has an active administrator."
                )

            user = user_model.objects.select_for_update().filter(email=email).first()
            created = user is None

            if created:
                if not full_name or not temporary_password:
                    raise AdministratorAssignmentError(
                        "Enter a full name and a temporary password for the new account."
                    )
                user = user_model.objects.create_user(
                    email=email,
                    full_name=full_name,
                    password=temporary_password,
                    must_change_password=True,
                )
            else:
                if user.account_type != user_model.AccountType.SACCO_USER:
                    raise AdministratorAssignmentError(
                        "Platform administrator accounts cannot be assigned to a SACCO."
                    )
                if not user.is_active:
                    raise AdministratorAssignmentError("That account is inactive.")
                if Membership.objects.filter(user=user, sacco=sacco).exists():
                    raise AdministratorAssignmentError(
                        "That user already has a membership in this SACCO."
                    )

            Membership.objects.create(
                user=user,
                sacco=sacco,
                role=Membership.Role.SACCO_ADMIN,
                status=Membership.Status.ACTIVE,
            )
    except IntegrityError as error:
        # Log only the SACCO id and constraint name: no email, name or password.
        logger.warning(
            "First administrator assignment hit a database constraint: "
            "sacco_id=%s constraint=%s",
            sacco_id,
            _constraint_name(error),
        )
        raise AdministratorAssignmentError(
            "The administrator could not be added. Please check the details "
            "and try again."
        ) from error

    return user, created