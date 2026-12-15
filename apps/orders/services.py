from decimal import Decimal

from django.db import transaction
from .models import Order, OrderItem
from apps.inventory.services import InventoryService


class OrderService:
    """Service for handling order operations"""
    
    @transaction.atomic
    def create_order(self, order_data):
        """
        Create order from cart
        order_data should contain:
        - user (optional)
        - first_name, last_name, email, phone
        - city, address
        - notes (optional)
        - payment_method
        - cart_items (list of dicts with product, quantity, subtotal)
        - total
        """
        
        # Extract data
        user = order_data.get('user')
        cart_items = order_data.pop('cart_items')
        # Shipping is billed by the courier according to its tariff - not added to the order total
        shipping_cost = Decimal('0.00')
        
        # Create order
        order = Order.objects.create(
            user=user,
            first_name=order_data['first_name'],
            last_name=order_data['last_name'],
            email=order_data['email'],
            phone=order_data['phone'],
            city=order_data['city'],
            address=order_data['address'],
            delivery_type=order_data.get('delivery_type') or 'address',
            courier_site_id=order_data.get('speedy_site_id') or None,
            courier_office_id=order_data.get('speedy_office_id') or None,
            courier_office_name=order_data.get('speedy_office_name', ''),
            is_company=order_data.get('is_company', False),
            company_name=order_data.get('company_name', ''),
            company_eik=order_data.get('company_eik', ''),
            company_vat_number=order_data.get('company_vat_number', ''),
            company_mol=order_data.get('company_mol', ''),
            company_address=order_data.get('company_address', ''),
            notes=order_data.get('notes', ''),
            payment_method=order_data.get('payment_method', 'cod'),
            subtotal=order_data['total'],
            shipping_cost=shipping_cost,
            total=order_data['total'] + shipping_cost,
            status='new'
        )
        
        # Create order items and reserve stock
        for item in cart_items:
            product = item['product']
            quantity = item['quantity']
            
            # Check stock availability (for a bundle the contained products decide)
            if not product.is_in_stock() or product.available_stock < quantity:
                # Rollback transaction
                raise ValueError(f'Insufficient stock for {product.name}')
            
            # Create order item
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                product_sku=product.sku,
                quantity=quantity,
                price=product.price,
                subtotal=item['subtotal']
            )
            
            # Reserve stock (a bundle reserves each product it contains)
            for component, units in product.stock_components(quantity):
                InventoryService.reserve_stock(component, units)
        
        return order
    
    @staticmethod
    def sync_inventory(order, previous_status=None):
        """
        Keep stock in line with the order status (idempotent):
        - confirmed/shipped/delivered: subtract the items from stock once
        - cancelled: put items back if already subtracted, otherwise release the reservation
        """
        from apps.inventory.models import StockMovement
        
        reference = f'Order #{order.order_number}'
        movements = StockMovement.objects.filter(reference=reference)
        deducted = movements.filter(movement_type='sale').count() > movements.filter(movement_type='return').count()
        
        if order.status in ('confirmed', 'shipped', 'delivered'):
            if not deducted:
                for item in order.items.select_related('product'):
                    for component, units in item.product.stock_components(item.quantity):
                        InventoryService.confirm_sale(
                            product=component,
                            quantity=units,
                            reference=reference
                        )
        elif order.status == 'cancelled':
            if deducted:
                for item in order.items.select_related('product'):
                    for component, units in item.product.stock_components(item.quantity):
                        InventoryService.adjust_stock(
                            component,
                            units,
                            movement_type='return',
                            reference=reference,
                            notes='Order cancelled'
                        )
            elif previous_status == 'new':
                for item in order.items.select_related('product'):
                    for component, units in item.product.stock_components(item.quantity):
                        InventoryService.release_reserved_stock(component, units)
    
    @transaction.atomic
    def confirm_order(self, order):
        """
        Confirm order (stock is updated by the order status signal)
        """
        if order.status != 'new':
            return False
        
        # Update order status
        order.status = 'confirmed'
        order.save()
        
        # Generate invoice
        from apps.invoices.services import InvoiceService
        invoice_service = InvoiceService()
        invoice_service.create_invoice_for_order(order)
        
        return True
    
    @transaction.atomic
    def cancel_order(self, order):
        """
        Cancel order (stock is updated by the order status signal)
        """
        if order.status in ['delivered', 'cancelled']:
            return False
        
        # Update order status
        order.status = 'cancelled'
        order.save()
        
        return True
    
    def get_order_statistics(self, date_from=None, date_to=None):
        """Get order statistics"""
        from django.db.models import Sum, Count, Avg
        from django.utils import timezone
        
        queryset = Order.objects.all()
        
        if date_from:
            queryset = queryset.filter(created_at__gte=date_from)
        if date_to:
            queryset = queryset.filter(created_at__lte=date_to)
        
        stats = queryset.aggregate(
            total_orders=Count('id'),
            total_revenue=Sum('total'),
            average_order_value=Avg('total')
        )
        
        return stats
