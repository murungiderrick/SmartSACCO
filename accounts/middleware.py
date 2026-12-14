from django.shortcuts import redirect
from django.urls import reverse


class MustChangePasswordMiddleware:
    """Keep users with a temporary password on the change-password page.

    While must_change_password is set, every request is redirected to the
    change-password page. Only that page and the logout routes are allowed,
    so typing another URL directly cannot bypass the requirement.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)

        if (
            user is not None
            and user.is_authenticated
            and getattr(user, "must_change_password", False)
            and request.path_info not in self.allowed_paths()
        ):
            return redirect("password_change")

        return self.get_response(request)

    @staticmethod
    def allowed_paths():
        return {
            reverse("password_change"),
            reverse("logout"),
            reverse("admin:logout"),
        }