from functools import wraps

from django.http import HttpResponseForbidden
from django.shortcuts import redirect

from accounts.models import User


def platform_admin_required(view_func):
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

        # Strict allow-list: only platform administrators may continue.
        # SACCO users are refused outright, not redirected.
        if request.user.account_type != User.AccountType.PLATFORM_ADMIN:
            return HttpResponseForbidden(
                "Platform administrator access is required."
            )

        return view_func(request, *args, **kwargs)

    return wrapped