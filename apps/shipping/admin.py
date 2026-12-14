from django.contrib import admin

from .models import Shipment


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ['shipment_number', 'order', 'courier', 'delivery_type', 'cod_amount', 'courier_price', 'created_at']
    list_filter = ['courier', 'delivery_type']
    search_fields = ['shipment_number', 'order__order_number']
    readonly_fields = [f.name for f in Shipment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
