from django.contrib import admin
from django.urls import include, path
from dashboard import (
    platform_administrator_views,
    platform_sacco_views,
    platform_views,
    views,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", views.home, name="home"),
    path("dashboard/", views.home, name="dashboard"),
    path("platform/", platform_views.platform_home, name="platform_dashboard"),
    path(
        "platform/saccos/",
        platform_sacco_views.sacco_list,
        name="platform_sacco_list",
    ),
    path(
        "platform/saccos/new/",
        platform_sacco_views.sacco_register,
        name="platform_sacco_register",
    ),
    path(
        "platform/saccos/<uuid:sacco_id>/status/",
        platform_sacco_views.sacco_set_status,
        name="platform_sacco_status",
    ),
    path(
        "platform/saccos/<uuid:sacco_id>/administrator/new/",
        platform_administrator_views.sacco_add_administrator,
        name="platform_sacco_add_administrator",
    ),
]