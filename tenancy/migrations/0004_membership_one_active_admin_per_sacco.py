from django.db import migrations, models


def refuse_if_duplicate_active_admins(apps, schema_editor):
    """Read-only guard. Never deletes or changes any membership."""
    Membership = apps.get_model("tenancy", "Membership")
    duplicates = (
        Membership.objects.filter(role="sacco_admin", status="active")
        .values("sacco_id")
        .annotate(n=models.Count("id"))
        .filter(n__gt=1)
    )
    sacco_ids = [str(row["sacco_id"]) for row in duplicates]

    if sacco_ids:
        raise RuntimeError(
            "Cannot add the one-active-administrator rule. These SACCOs have "
            "more than one active SACCO admin and must be resolved by hand "
            "first: " + ", ".join(sacco_ids)
        )


class Migration(migrations.Migration):

    dependencies = [
        (
            "tenancy",
            "0003_remove_sacco_tenancy_sacco_name_trimmed_nonblank_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(
            refuse_if_duplicate_active_admins, migrations.RunPython.noop
        ),
        migrations.AddConstraint(
            model_name="membership",
            constraint=models.UniqueConstraint(
                fields=("sacco",),
                condition=models.Q(("role", "sacco_admin"), ("status", "active")),
                name="tenancy_membership_one_active_admin_per_sacco",
            ),
        ),
    ]