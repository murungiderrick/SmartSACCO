from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import platform_admin_required
from tenancy.forms import SaccoRegistrationForm
from tenancy.models import Sacco


@platform_admin_required
def sacco_list(request):
    saccos = (
        Sacco.objects
        .annotate(membership_count=Count("memberships"))
        .order_by("name")
    )

    return render(
        request,
        "dashboard/platform_saccos.html",
        {"page_title": "SACCOs", "saccos": saccos},
    )


@platform_admin_required
def sacco_register(request):
    if request.method == "POST":
        form = SaccoRegistrationForm(request.POST)

        if form.is_valid():
            try:
                with transaction.atomic():
                    sacco = Sacco.objects.create(
                        name=form.cleaned_data["name"],
                        short_code=form.cleaned_data["short_code"],
                        status=Sacco.Status.ACTIVE,
                    )
            except IntegrityError:
                # The database constraints are the final safeguard, for
                # example when the same form is submitted twice at once.
                form.add_error(
                    None,
                    "This SACCO could not be registered. The name or short "
                    "code may already be in use.",
                )
            else:
                messages.success(
                    request,
                    f"{sacco.name} was registered and is now active.",
                )
                return redirect("platform_sacco_list")
    else:
        form = SaccoRegistrationForm()

    return render(
        request,
        "dashboard/platform_sacco_register.html",
        {"page_title": "Register SACCO", "form": form},
    )


# action name -> (statuses it may start from, status it moves to, past tense)
STATUS_ACTIONS = {
    "suspend": ({Sacco.Status.ACTIVE}, Sacco.Status.SUSPENDED, "suspended"),
    "reactivate": ({Sacco.Status.SUSPENDED}, Sacco.Status.ACTIVE, "reactivated"),
    "close": (
        {Sacco.Status.ACTIVE, Sacco.Status.SUSPENDED},
        Sacco.Status.CLOSED,
        "closed",
    ),
}


@platform_admin_required
@require_POST
def sacco_set_status(request, sacco_id):
    action = request.POST.get("action")

    if action not in STATUS_ACTIONS:
        messages.error(request, "Unknown action.")
        return redirect("platform_sacco_list")

    allowed_from, new_status, past_tense = STATUS_ACTIONS[action]

    with transaction.atomic():
        # Lock the row so two administrators acting at the same moment
        # cannot leave the SACCO in an inconsistent state.
        sacco = get_object_or_404(
            Sacco.objects.select_for_update(),
            pk=sacco_id,
        )

        if sacco.status not in allowed_from:
            messages.error(
                request,
                f"{sacco.name} is {sacco.get_status_display().lower()} "
                f"and cannot be changed that way.",
            )
            return redirect("platform_sacco_list")

        sacco.status = new_status
        sacco.save(update_fields=["status", "updated_at"])

    messages.success(request, f"{sacco.name} was {past_tense}.")
    return redirect("platform_sacco_list")