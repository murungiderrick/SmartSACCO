from django.db.models import Count, Q
from django.shortcuts import render

from accounts.decorators import platform_admin_required
from tenancy.models import Membership, Sacco


@platform_admin_required
def platform_home(request):
    totals = Sacco.objects.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=Sacco.Status.ACTIVE)),
        suspended=Count("id", filter=Q(status=Sacco.Status.SUSPENDED)),
        closed=Count("id", filter=Q(status=Sacco.Status.CLOSED)),
    )

    recent_saccos = (
        Sacco.objects
        .annotate(membership_count=Count("memberships"))
        .order_by("-created_at")[:10]
    )

    context = {
        "page_title": "Platform Overview",
        "stats": [
            {"label": "Total SACCOs", "value": totals["total"]},
            {"label": "Active SACCOs", "value": totals["active"]},
            {"label": "Suspended SACCOs", "value": totals["suspended"]},
            {"label": "Closed SACCOs", "value": totals["closed"]},
            {"label": "Total Memberships", "value": Membership.objects.count()},
        ],
        "recent_saccos": recent_saccos,
    }

    return render(request, "dashboard/platform_home.html", context)