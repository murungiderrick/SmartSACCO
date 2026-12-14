
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from tenancy.models import Membership


@login_required
def continue_after_login(request):
    user = request.user

    if user.account_type == user.AccountType.PLATFORM_ADMIN:
        request.session.pop("active_sacco_id", None)
        request.session.pop("active_membership_id", None)
        return redirect("platform_dashboard")

    request.session.pop("active_sacco_id", None)
    request.session.pop("active_membership_id", None)

    memberships = (
        Membership.objects
        .select_related("sacco")
        .filter(
            user=user,
            status=Membership.Status.ACTIVE,
            sacco__status="active",
        )
        .order_by("sacco__name")
    )

    count = memberships.count()

    if count == 0:
        return HttpResponseForbidden(
            "Your account has no active SACCO membership."
        )

    if count == 1:
        membership = memberships.first()
        request.session["active_sacco_id"] = str(membership.sacco_id)
        request.session["active_membership_id"] = str(membership.id)
        return redirect("dashboard")

    return render(
        request,
        "accounts/select_sacco.html",
        {"memberships": memberships},
    )


@login_required
@require_POST
def select_sacco(request):
    membership = get_object_or_404(
        Membership.objects.select_related("sacco"),
        id=request.POST.get("membership_id"),
        user=request.user,
        status=Membership.Status.ACTIVE,
        sacco__status="active",
    )

    request.session["active_sacco_id"] = str(membership.sacco_id)
    request.session["active_membership_id"] = str(membership.id)

    return redirect("dashboard")
