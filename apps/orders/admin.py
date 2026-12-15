from django.contrib import admin, messages
from django.db import transaction
from django.utils.html import format_html
from django.urls import path, reverse
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['product', 'product_name', 'product_sku', 'quantity', 'price', 'subtotal']
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number',
        'get_customer_name',
        'phone',
        'status_badge',
        'total_display',
        'payment_method',
        'created_at',
        'invoice_link'
    ]
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = [
        'order_number',
        'first_name',
        'last_name',
        'company_name',
        'email',
        'phone',
        'user__email'
    ]
    readonly_fields = [
        'order_number',
        'user',
        'first_name',
        'last_name',
        'email',
        'phone',
        'city',
        'address',
        'delivery_type',
        'is_company',
        'company_name',
        'company_eik',
        'company_vat_number',
        'company_mol',
        'company_address',
        'notes',
        'payment_method',
        'subtotal',
        'shipping_cost',
        'total',
        'waybill',
        'created_at',
        'updated_at'
    ]
    inlines = [OrderItemInline]
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'status', 'user')
        }),
        ('Customer Details', {
            'fields': ('first_name', 'last_name', 'email', 'phone')
        }),
        ('Delivery Address', {
            'fields': ('delivery_type', 'city', 'address')
        }),
        ('Company Details', {
            'fields': ('is_company', 'company_name', 'company_eik', 'company_vat_number', 'company_mol', 'company_address')
        }),
        ('Order Details', {
            'fields': ('notes', 'payment_method')
        }),
        ('Товарителница', {
            'fields': ('waybill',)
        }),
        ('Totals', {
            'fields': ('subtotal', 'shipping_cost', 'total')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_customer_name(self, obj):
        return obj.get_full_name()
    get_customer_name.short_description = 'Customer'
    
    def status_badge(self, obj):
        color = obj.get_status_display_color()
        colors_map = {
            'info': '#17a2b8',
            'primary': '#007bff',
            'warning': '#ffc107',
            'success': '#28a745',
            'danger': '#dc3545',
            'secondary': '#6c757d',
        }
        bg_color = colors_map.get(color, '#6c757d')
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 5px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            bg_color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def total_display(self, obj):
        return format_html(
            '<strong>{} €</strong>',
            obj.total
        )
    total_display.short_description = 'Total'
    
    def invoice_link(self, obj):
        if obj.status in ['confirmed', 'shipped', 'delivered']:
            try:
                invoice = obj.invoice
                url = reverse('admin:invoices_invoice_change', args=[invoice.id])
                return format_html(
                    '<a href="{}" target="_blank">View Invoice</a>',
                    url
                )
            except:
                return '-'
        return '-'
    invoice_link.short_description = 'Invoice'
    
    def waybill(self, obj):
        from apps.shipping.admin_views import waybill_box
        return waybill_box(obj)
    waybill.short_description = 'Товарителница'
    
    def get_urls(self):
        from functools import partial
        from apps.shipping import admin_views
        
        def view(func):
            return self.admin_site.admin_view(partial(func, self))
        
        custom = [
            path('waybill/sites/', view(admin_views.lookup_sites), name='orders_order_waybill_sites'),
            path('waybill/offices/', view(admin_views.lookup_offices), name='orders_order_waybill_offices'),
            path('<int:order_id>/waybill/', view(admin_views.waybill_create), name='orders_order_waybill_create'),
            path('<int:order_id>/waybill/pdf/', view(admin_views.waybill_pdf), name='orders_order_waybill_pdf'),
        ]
        return custom + super().get_urls()
    
    def has_add_permission(self, request):
        # Orders are created through website, not admin
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Only superusers may delete orders (e.g. test orders); staff can only cancel
        return request.user.is_superuser
    
    def _release_stock(self, order):
        """Return/release stock for an order that is about to be deleted (no email, no save)."""
        from .services import OrderService
        previous = order.status
        order.status = 'cancelled'
        OrderService.sync_inventory(order, previous)
    
    @transaction.atomic
    def delete_model(self, request, obj):
        self._release_stock(obj)
        super().delete_model(request, obj)
    
    @transaction.atomic
    def delete_queryset(self, request, queryset):
        for order in queryset:
            self._release_stock(order)
        super().delete_queryset(request, queryset)
    
    # Custom actions
    actions = [
        'mark_as_confirmed', 'mark_as_shipped', 'mark_as_delivered', 'mark_as_cancelled',
        'cancel_waybill',
    ]
    
    @admin.action(description='Анулирай товарителницата (Спиди)')
    def cancel_waybill(self, request, queryset):
        from apps.shipping import speedy
        done = 0
        for order in queryset:
            shipment = getattr(order, 'shipment', None)
            if not shipment:
                continue
            try:
                speedy.cancel_shipment(shipment.shipment_number)
            except speedy.SpeedyError as exc:
                self.message_user(request, f'{order.order_number}: Спиди: {exc}', messages.ERROR)
                continue
            shipment.delete()
            done += 1
        self.message_user(request, f'Анулирани товарителници: {done}.')
    
    def _set_status(self, request, queryset, status, label):
        # save() per order (not queryset.update) so signals fire and the customer gets an email
        count = 0
        for order in queryset:
            if order.status != status:
                order.status = status
                order.save()
                count += 1
        self.message_user(request, f'{count} orders marked as {label}.')
    
    def mark_as_confirmed(self, request, queryset):
        self._set_status(request, queryset, 'confirmed', 'confirmed')
    mark_as_confirmed.short_description = "Mark as Confirmed"
    
    def mark_as_shipped(self, request, queryset):
        self._set_status(request, queryset, 'shipped', 'shipped')
    mark_as_shipped.short_description = "Mark as Shipped"
    
    def mark_as_delivered(self, request, queryset):
        self._set_status(request, queryset, 'delivered', 'delivered')
    mark_as_delivered.short_description = "Mark as Delivered"
    
    def mark_as_cancelled(self, request, queryset):
        self._set_status(request, queryset, 'cancelled', 'cancelled')
    mark_as_cancelled.short_description = "Mark as Cancelled"


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product_name', 'quantity', 'price', 'subtotal']
    list_filter = ['order__created_at']
    search_fields = ['order__order_number', 'product_name', 'product_sku']
    readonly_fields = ['order', 'product', 'product_name', 'product_sku', 'quantity', 'price', 'subtotal']
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        # Needed so superusers can delete an order together with its items
        return request.user.is_superuser
