
from django.contrib.auth import views as auth_views
from django.urls import path, reverse

from accounts import password_views, views


class SmartSACCOLoginView(auth_views.LoginView):

    def get_success_url(self):
        # Always pass through SACCO authorization.
        # Never allow a supplied "next" URL to bypass this step.
        return reverse("continue_after_login")


urlpatterns = [
    path(
        "login/",
        SmartSACCOLoginView.as_view(
            template_name="accounts/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "continue/",
        views.continue_after_login,
        name="continue_after_login",
    ),
    path(
        "select-sacco/",
        views.select_sacco,
        name="select_sacco",
    ),
     path("change-password/",
        password_views.SmartSACCOPasswordChangeView.as_view(),
        name="password_change",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
]
