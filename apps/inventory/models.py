from django.conf import settings
from django.db import models
from apps.core.models import SoftDeleteModel, TimeStampedModel


class Vendor(SoftDeleteModel):
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name


class InventoryCategory(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Inventory Categories"

    def __str__(self):
        return self.name


class InventoryItem(SoftDeleteModel):
    category = models.ForeignKey(InventoryCategory, on_delete=models.SET_NULL, null=True, related_name="items")
    sku = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    item_type = models.CharField(max_length=20, choices=[("ASSET", "Fixed Asset"), ("STATIONERY", "Stationery"), ("CONSUMABLE", "Consumable")], default="STATIONERY")
    quantity_in_stock = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.name} ({self.sku})"


class PurchaseRecord(TimeStampedModel):
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="purchases")
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="purchases")
    quantity = models.PositiveIntegerField()
    total_cost = models.DecimalField(max_digits=12, decimal_places=2)
    purchase_date = models.DateField()
    invoice_number = models.CharField(max_length=64, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)


class StockIssue(TimeStampedModel):
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="issues")
    issued_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_inventory")
    quantity = models.PositiveIntegerField()
    issue_date = models.DateField(auto_now_add=True)
    remarks = models.CharField(max_length=255, blank=True)
