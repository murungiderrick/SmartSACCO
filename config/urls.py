
from django.contrib import admin
from django.urls import include, path
from dashboard import platform_views, views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", views.home, name="home"),
    path("dashboard/", views.home, name="dashboard"),
    path("platform/", platform_views.platform_home, name="platform_dashboard"), 
]
