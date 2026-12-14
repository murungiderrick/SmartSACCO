
from django.shortcuts import render

from tenancy.decorators import sacco_required


@sacco_required
def home(request):
    context = {
        "page_title": "Overview",
        "sacco": request.sacco,
        "membership": request.membership,
        "stats": [
            {
                "label": "Total Members",
                "value": "1,248",
                "change": "Sample data",
                "icon": "users",
            },
            {
                "label": "Total Savings",
                "value": "UGX 284.5M",
                "change": "Sample data",
                "icon": "wallet",
            },
            {
                "label": "Active Loans",
                "value": "UGX 96.2M",
                "change": "Sample data",
                "icon": "landmark",
            },
            {
                "label": "Loan Repayments",
                "value": "UGX 12.8M",
                "change": "Sample data",
                "icon": "refresh",
            },
        ],
    }

    return render(request, "dashboard/home.html", context)
