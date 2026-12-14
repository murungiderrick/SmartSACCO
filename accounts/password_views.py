from django.contrib.auth.views import PasswordChangeView
from django.urls import reverse_lazy

from accounts.forms import ForcedPasswordChangeForm


class SmartSACCOPasswordChangeView(PasswordChangeView):
    """Change-password page. Requires login (inherited from Django).

    Django keeps the user logged in after the change by refreshing the
    session. Afterwards the user continues through normal SACCO
    authorization, never to an arbitrary address.
    """

    form_class = ForcedPasswordChangeForm
    template_name = "accounts/change_password.html"
    success_url = reverse_lazy("continue_after_login")