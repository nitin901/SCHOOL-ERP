from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from apps.accounts.models import UserRole
from .models import InventoryItem, PurchaseRecord, StockIssue


@login_required
def item_list(request):
    if not (request.user.is_admin_role or request.user.role in (UserRole.ACCOUNTANT, UserRole.HR_MANAGER)):
        raise PermissionDenied()
    return render(
        request,
        "erp/inventory/item_list.html",
        {
            "items": InventoryItem.objects.select_related("category").all(),
            "purchases": PurchaseRecord.objects.select_related("vendor", "item")[:20],
            "issues": StockIssue.objects.select_related("item", "issued_to")[:20],
        },
    )
