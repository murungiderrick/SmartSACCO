from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import platform_admin_required
from tenancy.forms import FirstSaccoAdminForm
from tenancy.models import Sacco
from tenancy.services import AdministratorAssignmentError, assign_first_administrator


@platform_admin_required
def sacco_add_administrator(request, sacco_id):
    sacco = get_object_or_404(Sacco, pk=sacco_id)

    if sacco.status != Sacco.Status.ACTIVE:
        messages.error(
            request,
            f"{sacco.name} is {sacco.get_status_display().lower()}. "
            "Administrators can only be added to active SACCOs.",
        )
        return redirect("platform_sacco_list")

    if request.method == "POST":
        form = FirstSaccoAdminForm(request.POST)

        if form.is_valid():
            try:
                user, created = assign_first_administrator(
                    sacco_id=sacco.pk,
                    email=form.cleaned_data["email"],
                    full_name=form.cleaned_data["full_name"],
                    temporary_password=form.cleaned_data["temporary_password"],
                )
            except AdministratorAssignmentError as error:
                form.add_error(None, str(error))
            else:
                detail = (
                    " They must set a new password when they first sign in."
                    if created
                    else " Their existing account was not changed."
                )
                messages.success(
                    request,
                    f"{user.email} was added as administrator of {sacco.name}.{detail}",
                )
                return redirect("platform_sacco_list")
    else:
        form = FirstSaccoAdminForm()

    return render(
        request,
        "dashboard/platform_sacco_administrator.html",
        {"page_title": "Add administrator", "sacco": sacco, "form": form},
    )