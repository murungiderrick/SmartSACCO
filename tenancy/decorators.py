
from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from tenancy.models import Membership


def sacco_required(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):

        # Require an authenticated user.
        if not request.user.is_authenticated:
            return redirect("login")

        # Inactive accounts must not access the platform.
        if not request.user.is_active:
            return HttpResponseForbidden(
                "Your account is inactive."
            )

        # Platform administrators use a separate area.
        if request.user.account_type == "platform_admin":
            return redirect("admin:index")

        # Retrieve the SACCO selection from the session.
        sacco_id = request.session.get("active_sacco_id")
        membership_id = request.session.get("active_membership_id")

        # No selection: send the user through membership resolution.
        if not sacco_id or not membership_id:
            return redirect("continue_after_login")

        # Revalidate the selection against the database.
        membership = (
            Membership.objects
            .select_related("sacco", "user")
            .filter(
                id=membership_id,
                sacco_id=sacco_id,
                user=request.user,
                status=Membership.Status.ACTIVE,
                sacco__status="active",
            )
            .first()
        )

        # Reject stale, invalid or unauthorised selections.
        if membership is None:
            request.session.pop("active_sacco_id", None)
            request.session.pop("active_membership_id", None)
            return redirect("continue_after_login")

        # Make the authorised tenant context available to the view.
        request.membership = membership
        request.sacco = membership.sacco

        return view_func(request, *args, **kwargs)

    return wrapped