from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from apps.accounts.models import UserRole
from .models import FeeStructure, StudentFee


@login_required
def fee_list(request):
    qs = StudentFee.objects.select_related("student__user", "student__current_class", "fee_structure__category")
    if request.user.role == UserRole.STUDENT:
        qs = qs.filter(student__user=request.user)
    elif request.user.role == UserRole.PARENT:
        qs = qs.filter(student__parent__user=request.user)
    return render(
        request,
        "erp/fees/fee_list.html",
        {"invoices": qs[:100], "structures": FeeStructure.objects.select_related("school_class", "category")},
    )
