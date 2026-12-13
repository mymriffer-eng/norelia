from decimal import Decimal, ROUND_HALF_UP
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from apps.orders.models import Order
from apps.shop.models import Product

CENT = Decimal('0.01')


def get_vat_rate():
    """VAT rate as Decimal, e.g. Decimal('0.20')"""
    return Decimal(str(getattr(settings, 'VAT_RATE', '0.20')))


def split_vat(gross):
    """Split a gross (VAT included) amount into (net, vat)."""
    gross = Decimal(gross or 0)
    net = (gross / (1 + get_vat_rate())).quantize(CENT, rounding=ROUND_HALF_UP)
    return net, gross - net


class Invoice(models.Model):
    """Invoices for orders"""
    
    order = models.OneToOneField(
        Order,
        on_delete=models.PROTECT,
        related_name='invoice',
        verbose_name='Поръчка',
        null=True,
        blank=True,
        help_text='Свържете с поръчка или оставете празно за ръчна фактура'
    )
    
    invoice_number = models.CharField(
        max_length=50, unique=True, blank=True, editable=False,
        verbose_name='Номер на фактура',
        help_text='Задава се автоматично'
    )
    invoice_date = models.DateField(verbose_name='Дата на фактура')
    
    # Customer type
    is_company = models.BooleanField(default=False, verbose_name='Фирмен клиент')
    
    PAYMENT_CHOICES = [
        ('cod', 'Наложен платеж'),
        ('bank', 'Банков превод'),
    ]
    payment_method = models.CharField(
        max_length=10, choices=PAYMENT_CHOICES, default='cod',
        verbose_name='Начин на плащане',
        help_text='При банков превод във фактурата се показват данните на фирмената сметка'
    )
    
    # Customer details (manual entry)
    customer_name = models.CharField(max_length=200, verbose_name='Име на клиент / Фирма')
    customer_email = models.EmailField(verbose_name='Имейл', blank=True)
    customer_phone = models.CharField(max_length=20, verbose_name='Телефон')
    customer_address = models.TextField(verbose_name='Адрес')
    
    # Company specific fields
    company_vat = models.CharField(max_length=50, blank=True, verbose_name='ЕИК/Булстат', help_text='За фирмени клиенти')
    company_vat_number = models.CharField(max_length=50, blank=True, verbose_name='ДДС номер', help_text='За регистрирани по ДДС')
    company_mol = models.CharField(max_length=200, blank=True, verbose_name='МОЛ', help_text='Материално отговорно лице')
    
    # Invoice amounts
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Междинна сума (с ДДС)')
    trade_discount_percent = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0, 
        verbose_name='Търговска отстъпка (%)',
        help_text='Процент отстъпка за фирми'
    )
    trade_discount_amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0, 
        verbose_name='Сума отстъпка (€)'
    )
    subtotal_after_discount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0, 
        verbose_name='Сума след отстъпка'
    )
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Доставка')
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Обща сума (с ДДС)')
    
    # Notes
    notes = models.TextField(blank=True, verbose_name='Бележки')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Фактура'
        verbose_name_plural = 'Фактури'
        ordering = ['-invoice_date', '-invoice_number']
        indexes = [
            models.Index(fields=['invoice_number']),
            models.Index(fields=['-invoice_date']),
        ]
    
    def __str__(self):
        return f'Фактура {self.invoice_number}'
    
    @property
    def total_net(self):
        """Total without VAT"""
        return split_vat(self.total)[0]
    
    @property
    def total_vat(self):
        """VAT amount included in the total"""
        return split_vat(self.total)[1]
    
    def calculate_discount(self):
        """Calculate trade discount amount"""
        if self.trade_discount_percent > 0:
            self.trade_discount_amount = ((self.subtotal * self.trade_discount_percent) / 100).quantize(CENT)
            self.subtotal_after_discount = self.subtotal - self.trade_discount_amount
        else:
            self.trade_discount_amount = 0
            self.subtotal_after_discount = self.subtotal
        
        # Calculate total
        self.total = self.subtotal_after_discount + self.shipping_cost
    
    def update_subtotal(self):
        """Update subtotal from items"""
        from django.db.models import Sum
        items_total = self.items.aggregate(total=Sum('subtotal'))['total'] or 0
        self.subtotal = items_total
        self.calculate_discount()
        self.save()
    
    def save(self, *args, **kwargs):
        """Override save to calculate discount and total"""
        # Generate invoice number if not set
        if not self.invoice_number:
            self.invoice_number = self.generate_invoice_number()
        
        # Calculate discount and total
        self.calculate_discount()
        
        super().save(*args, **kwargs)
    
    @staticmethod
    def generate_invoice_number():
        """Generate the next sequential invoice number: 10 digits, e.g. 0000000001"""
        from django.conf import settings
        
        last_number = 0
        for number in Invoice.objects.values_list('invoice_number', flat=True):
            match = re.search(r'(\d+)$', number or '')
            if match:
                last_number = max(last_number, int(match.group(1)))
        
        if last_number:
            next_number = last_number + 1
        else:
            next_number = getattr(settings, 'INVOICE_START_NUMBER', 1)
        
        return f'{next_number:010d}'


class CatalogService(models.Model):
    """Services (or other non-stock items) that can be added to invoices by code"""
    
    code = models.CharField(max_length=50, unique=True, verbose_name='Код')
    name = models.CharField(max_length=200, verbose_name='Наименование')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена с ДДС (€)')
    is_active = models.BooleanField(default=True, verbose_name='Активна')
    
    class Meta:
        verbose_name = 'Услуга'
        verbose_name_plural = 'Услуги'
        ordering = ['code']
    
    def __str__(self):
        return f'{self.code} - {self.name}'


def lookup_catalog_item(code):
    """Find a product (by SKU) or a service (by code). Returns (name, gross_price) or None."""
    code = (code or '').strip()
    if not code:
        return None
    product = Product.objects.filter(sku__iexact=code).first()
    if product:
        return product.name, product.price
    service = CatalogService.objects.filter(code__iexact=code, is_active=True).first()
    if service:
        return service.name, service.price
    return None


class InvoiceItem(models.Model):
    """Items in invoice. Prices are entered/stored with VAT included."""
    
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Фактура'
    )
    
    product_sku = models.CharField(
        max_length=50, blank=True, verbose_name='Код',
        help_text='Код на продукт (SKU) или услуга - попълва наименованието и цената автоматично'
    )
    product_name = models.CharField(max_length=200, blank=True, verbose_name='Наименование')
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')
    price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        verbose_name='Ед. цена с ДДС (€)'
    )
    subtotal = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name='Сума с ДДС (€)', editable=False
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Артикул във фактура'
        verbose_name_plural = 'Артикули във фактури'
        ordering = ['id']
    
    def __str__(self):
        return f'{self.product_name} x {self.quantity}'
    
    def fill_from_catalog(self):
        """Fill empty name/price from product or service matching the code"""
        found = lookup_catalog_item(self.product_sku)
        if found:
            name, price = found
            if not self.product_name:
                self.product_name = name
            if self.price is None:
                self.price = price
        return found
    
    def clean(self):
        self.fill_from_catalog()
        if not self.product_name:
            raise ValidationError('Въведете код на продукт/услуга или наименование.')
        if self.price is None:
            raise ValidationError('Въведете цена или валиден код на продукт/услуга.')
    
    @property
    def unit_price_net(self):
        return split_vat(self.price)[0]
    
    @property
    def subtotal_net(self):
        return split_vat(self.subtotal)[0]
    
    @property
    def subtotal_vat(self):
        return split_vat(self.subtotal)[1]
    
    def _product(self, sku=None):
        sku = self.product_sku if sku is None else sku
        return Product.objects.filter(sku__iexact=sku).first() if sku else None
    
    def _sync_stock(self, old_product, old_quantity):
        """Manual invoices (not linked to an order) subtract sold products from stock"""
        from apps.inventory.services import InventoryService
        reference = f'Фактура {self.invoice.invoice_number}'
        new_product = self._product()
        if old_product and new_product and old_product.pk == new_product.pk:
            delta = self.quantity - old_quantity
            if delta > 0:
                InventoryService.adjust_stock(new_product, -delta, 'sale', reference)
            elif delta < 0:
                InventoryService.adjust_stock(new_product, -delta, 'return', reference)
            return
        if old_product:
            InventoryService.adjust_stock(old_product, old_quantity, 'return', reference)
        if new_product:
            InventoryService.adjust_stock(new_product, -self.quantity, 'sale', reference)
    
    def save(self, *args, **kwargs):
        """Calculate subtotal before saving"""
        self.fill_from_catalog()
        if self.price is None:
            self.price = Decimal('0.00')
        self.subtotal = self.price * self.quantity
        
        old = InvoiceItem.objects.filter(pk=self.pk).first() if self.pk else None
        old_product = old._product() if old else None
        old_quantity = old.quantity if old else 0
        
        super().save(*args, **kwargs)
        
        if self.invoice.order_id is None:
            self._sync_stock(old_product, old_quantity)
        
        # Update invoice subtotal
        self.invoice.update_subtotal()
    
    def delete(self, *args, **kwargs):
        """Update invoice subtotal after deleting"""
        invoice = self.invoice
        product = self._product() if invoice.order_id is None else None
        quantity = self.quantity
        super().delete(*args, **kwargs)
        if product:
            from apps.inventory.services import InventoryService
            InventoryService.adjust_stock(
                product, quantity, 'return', f'Фактура {invoice.invoice_number}'
            )
        invoice.update_subtotal()
