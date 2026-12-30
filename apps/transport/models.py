from django.db import models
from apps.core.models import SoftDeleteModel, TimeStampedModel


class Vehicle(SoftDeleteModel):
    registration_number = models.CharField(max_length=32, unique=True, db_index=True)
    vehicle_model = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(default=40)
    driver_name = models.CharField(max_length=120)
    driver_phone = models.CharField(max_length=20)
    driver_license = models.CharField(max_length=40)
    gps_device_id = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.registration_number} ({self.vehicle_model})"


class Route(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="routes")
    start_point = models.CharField(max_length=150)
    end_point = models.CharField(max_length=150)
    monthly_fee = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return self.name


class BusStop(TimeStampedModel):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    name = models.CharField(max_length=150)
    pickup_time = models.TimeField()
    drop_time = models.TimeField()
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["route", "order"]

    def __str__(self):
        return f"{self.route.name} - {self.name}"


class TransportAllocation(TimeStampedModel):
    student = models.OneToOneField("students.Student", on_delete=models.CASCADE, related_name="transport_allocation")
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="allocations")
    bus_stop = models.ForeignKey(BusStop, on_delete=models.PROTECT, related_name="allocations")
    is_active = models.BooleanField(default=True)


class VehicleMaintenance(TimeStampedModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="maintenance_records")
    service_date = models.DateField()
    description = models.TextField()
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    next_service_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-service_date"]
