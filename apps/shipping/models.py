from django.db import models

from apps.orders.models import Order


class Shipment(models.Model):
    """Courier waybill created for an order"""

    COURIER_CHOICES = [
        ('speedy', 'Спиди'),
        ('econt', 'Еконт'),
    ]
    DELIVERY_CHOICES = [
        ('address', 'До адрес'),
        ('office', 'До офис'),
    ]
    PAYER_CHOICES = [
        ('sender', 'Подател (магазинът)'),
        ('recipient', 'Получател (клиентът)'),
    ]

    order = models.OneToOneField(
        Order, on_delete=models.PROTECT, related_name='shipment', verbose_name='Поръчка'
    )
    courier = models.CharField(max_length=10, choices=COURIER_CHOICES, default='speedy', verbose_name='Куриер')
    delivery_type = models.CharField(max_length=10, choices=DELIVERY_CHOICES, verbose_name='Доставка')
    site_id = models.BigIntegerField(null=True, blank=True, verbose_name='ID на населено място')
    site_name = models.CharField(max_length=200, blank=True, verbose_name='Населено място')
    office_id = models.IntegerField(null=True, blank=True, verbose_name='ID на офис')
    office_name = models.CharField(max_length=255, blank=True, verbose_name='Офис')
    weight = models.DecimalField(max_digits=6, decimal_places=2, default=1, verbose_name='Тегло (кг)')
    courier_payer = models.CharField(max_length=10, choices=PAYER_CHOICES, verbose_name='Плаща доставката')
    cod_amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Наложен платеж (€)')
    shipment_number = models.CharField(max_length=50, unique=True, verbose_name='Номер на товарителница')
    courier_price = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='Цена на куриера (€)'
    )
    pickup_date = models.DateField(null=True, blank=True, verbose_name='Дата на вземане')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Създадена')

    class Meta:
        verbose_name = 'Товарителница'
        verbose_name_plural = 'Товарителници'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_courier_display()} {self.shipment_number}'
