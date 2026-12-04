from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify
from django.urls import reverse


class Category(models.Model):
    """Product categories"""
    name = models.CharField(max_length=200, unique=True, verbose_name='Име')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='URL')
    description = models.TextField(blank=True, verbose_name='Описание')
    image = models.ImageField(upload_to='categories/', blank=True, null=True, verbose_name='Изображение')
    
    # SEO fields
    seo_title = models.CharField(max_length=200, blank=True, verbose_name='SEO Title')
    seo_description = models.TextField(blank=True, verbose_name='SEO Description')
    
    is_active = models.BooleanField(default=True, verbose_name='Активна')
    order = models.IntegerField(default=0, verbose_name='Подредба')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['order', 'name']
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('shop:category_detail', kwargs={'slug': self.slug})
    
    def get_products_count(self):
        return self.products.filter(is_active=True).count()


class Product(models.Model):
    """Product model"""
    name = models.CharField(max_length=200, verbose_name='Име на продукт')
    slug = models.SlugField(max_length=200, unique=True, verbose_name='URL')
    sku = models.CharField(max_length=50, unique=True, verbose_name='SKU')
    brand = models.CharField(max_length=100, blank=True, verbose_name='Марка')
    category = models.ForeignKey(
        Category, 
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='products',
        verbose_name='Категория'
    )
    
    short_description = models.CharField(max_length=500, blank=True, verbose_name='Кратко описание')
    description = models.TextField(blank=True, verbose_name='Описание')
    
    # Pricing
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена')
    old_price = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        blank=True, 
        null=True,
        verbose_name='Стара цена'
    )
    
    # Stock (managed by inventory app)
    stock_quantity = models.IntegerField(default=0, verbose_name='Налична наличност')
    
    # A bundle is sold as one product but its stock comes from the products it contains
    is_bundle = models.BooleanField(
        default=False,
        verbose_name='Комплект',
        help_text='Наличността се изчислява от продуктите в комплекта. Добавете ги в секцията "Съдържание на комплекта".'
    )
    
    # Main image
    image = models.ImageField(upload_to='products/', verbose_name='Главно изображение')
    
    # SEO fields
    meta_title = models.CharField(max_length=200, blank=True, verbose_name='Meta Title')
    meta_description = models.TextField(blank=True, verbose_name='Meta Description')
    
    # Status
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    is_featured = models.BooleanField(default=False, verbose_name='Препоръчан')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Продукт'
        verbose_name_plural = 'Продукти'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['slug']),
            models.Index(fields=['sku']),
            models.Index(fields=['-created_at']),
        ]
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        
        # Auto-generate meta fields if not provided
        if not self.meta_title:
            self.meta_title = self.name
        if not self.meta_description and self.short_description:
            self.meta_description = self.short_description
        
        super().save(*args, **kwargs)
    
    def get_absolute_url(self):
        return reverse('shop:product_detail', kwargs={'slug': self.slug})
    
    @property
    def available_stock(self):
        """Units that can be sold; for a bundle the limiting component decides"""
        if not self.is_bundle:
            return self.stock_quantity
        counts = [
            max(0, item.product.stock_quantity) // item.quantity
            for item in self.bundle_items.select_related('product')
            if item.quantity > 0
        ]
        return min(counts) if counts else 0
    
    def stock_components(self, quantity=1):
        """(product, units) pairs whose stock is used when selling `quantity` of this product"""
        if not self.is_bundle:
            return [(self, quantity)]
        return [
            (item.product, item.quantity * quantity)
            for item in self.bundle_items.select_related('product')
        ]
    
    @property
    def bundle_regular_price(self):
        """Price of the bundle contents when bought separately"""
        return sum(
            (item.product.price * item.quantity for item in self.bundle_items.select_related('product')),
            Decimal('0.00'),
        )
    
    @property
    def bundle_savings(self):
        """How much is saved compared to buying the contents separately (0 if nothing)"""
        return max(Decimal('0.00'), self.bundle_regular_price - self.price)
    
    def is_in_stock(self):
        """Check if product is in stock"""
        return self.available_stock > 0
    
    def get_discount_percentage(self):
        """Calculate discount percentage"""
        if self.old_price and self.old_price > self.price:
            discount = ((self.old_price - self.price) / self.old_price) * 100
            return int(discount)
        return 0
    
    def get_related_products(self, limit=4):
        """Get related products from same category"""
        return Product.objects.filter(
            category=self.category,
            is_active=True
        ).exclude(id=self.id)[:limit]


class BundleItem(models.Model):
    """A product (with quantity) that is part of a bundle"""
    bundle = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='bundle_items',
        verbose_name='Комплект'
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='in_bundles',
        verbose_name='Продукт'
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')
    
    class Meta:
        verbose_name = 'Продукт в комплект'
        verbose_name_plural = 'Съдържание на комплекта'
        constraints = [
            models.UniqueConstraint(fields=['bundle', 'product'], name='unique_product_per_bundle'),
        ]
    
    def __str__(self):
        return f'{self.product.name} x {self.quantity}'
    
    def clean(self):
        if self.quantity < 1:
            raise ValidationError({'quantity': 'Количеството трябва да е поне 1.'})
        if self.product_id and self.bundle_id:
            if self.product_id == self.bundle_id:
                raise ValidationError({'product': 'Комплектът не може да съдържа себе си.'})
            if self.product.is_bundle:
                raise ValidationError({'product': 'Комплектът не може да съдържа друг комплект.'})


class ProductImage(models.Model):
    """Additional product images"""
    product = models.ForeignKey(
        Product, 
        on_delete=models.CASCADE, 
        related_name='images',
        verbose_name='Продукт'
    )
    image = models.ImageField(upload_to='products/', verbose_name='Изображение')
    order = models.IntegerField(default=0, verbose_name='Подредба')
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Изображение на продукт'
        verbose_name_plural = 'Изображения на продукти'
        ordering = ['order', 'created_at']
    
    def __str__(self):
        return f'{self.product.name} - Image {self.id}'
