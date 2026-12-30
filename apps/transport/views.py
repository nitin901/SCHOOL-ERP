from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from .models import Route, TransportAllocation, Vehicle, VehicleMaintenance


@login_required
def vehicle_list(request):
    return render(
        request,
        "erp/transport/vehicle_list.html",
        {
            "vehicles": Vehicle.objects.all(),
            "routes": Route.objects.select_related("vehicle").prefetch_related("stops").all(),
            "allocations": TransportAllocation.objects.select_related("student__user", "route", "bus_stop")[:50],
            "maintenance": VehicleMaintenance.objects.select_related("vehicle")[:20],
        },
    )
