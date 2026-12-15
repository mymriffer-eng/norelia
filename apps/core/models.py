from django.db import models
from django.utils.crypto import get_random_string


def _newsletter_token():
    return get_random_string(40)


def format_vat_number(value):
    """VAT number with the BG prefix, or empty string if no value"""
    value = (value or '').replace(' ', '').upper()
    if not value:
        return ''
    return value if value.startswith('BG') else f'BG{value}'


class SiteSettings(models.Model):
    """
    Site-wide settings for Norelia shop.
    Only one instance should exist.
    """
    site_name = models.CharField(max_length=100, default='Norelia')
    site_description = models.TextField(default='Korean Cosmetics Shop')
    
    # Contact info
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    
    # Social media
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    
    # SEO
    meta_keywords = models.TextField(blank=True, help_text='Comma separated keywords')
    
    # Business info
    company_name = models.CharField(max_length=200, blank=True)
    company_vat = models.CharField(max_length=50, blank=True, verbose_name='ЕИК')
    company_vat_number = models.CharField(
        max_length=50, blank=True, verbose_name='ДДС номер',
        help_text='Попълва се само ако фирмата е регистрирана по ЗДДС. Префиксът BG се добавя автоматично.'
    )
    company_address = models.TextField(blank=True)
    
    # Bank account shown on invoices paid by bank transfer
    bank_name = models.CharField(max_length=200, blank=True, verbose_name='Банка')
    bank_iban = models.CharField(max_length=50, blank=True, verbose_name='IBAN')
    bank_bic = models.CharField(max_length=20, blank=True, verbose_name='BIC/SWIFT')
    
    # Settings
    christmas_theme = models.BooleanField(
        default=False,
        verbose_name='Коледна украса',
        help_text='Включва снеговалеж, коледни светлини и празнична лента на сайта.'
    )
    free_shipping_threshold = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=100,
        help_text='Order total for free shipping'
    )
    speedy_dropoff_office_id = models.PositiveIntegerField(
        null=True, blank=True,
        verbose_name='Офис на Спиди, където предавам пратките (ID)',
        help_text='Ако сам занасяте пратките в офис, отпада таксата за взимане от адрес. Оставете празно, ако куриерът взима от адрес.'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Site Settings'
        verbose_name_plural = 'Site Settings'
    
    def __str__(self):
        return self.site_name
    
    @property
    def vat_number(self):
        """VAT number with the BG prefix, or empty if not VAT registered"""
        return format_vat_number(self.company_vat_number)
    
    def save(self, *args, **kwargs):
        # Ensure only one instance exists
        if not self.pk and SiteSettings.objects.exists():
            raise ValueError('Only one SiteSettings instance is allowed')
        return super().save(*args, **kwargs)


class Newsletter(models.Model):
    """
    Newsletter subscriptions (double opt-in).
    Only send to rows with is_active=True AND is_confirmed=True.
    """
    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    is_confirmed = models.BooleanField(default=False, verbose_name='Потвърден абонамент')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата на съгласието')
    token = models.CharField(max_length=40, default=_newsletter_token, editable=False, db_index=True)
    
    class Meta:
        verbose_name = 'Newsletter Subscription'
        verbose_name_plural = 'Newsletter Subscriptions'
        ordering = ['-subscribed_at']
    
    def __str__(self):
        return self.email


class Testimonial(models.Model):
    """Customer testimonials"""
    name = models.CharField(max_length=100)
    text = models.TextField()
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)], default=5)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    order = models.IntegerField(default=0, help_text='Display order')
    
    class Meta:
        verbose_name = 'Testimonial'
        verbose_name_plural = 'Testimonials'
        ordering = ['order', '-created_at']
    
    def __str__(self):
        return f'{self.name} - {self.rating} stars'


class HeroSlide(models.Model):
    """Slide shown in the carousel in the hero section of the homepage"""
    image = models.ImageField(upload_to='hero/', verbose_name='Снимка', help_text='Препоръчително: хоризонтална снимка, поне 1200x800 px')
    alt_text = models.CharField(max_length=200, blank=True, verbose_name='Описание на снимката')
    link_url = models.CharField(max_length=300, blank=True, verbose_name='Връзка (по избор)', help_text='Напр. /categories/ или пълен адрес')
    order = models.IntegerField(default=0, verbose_name='Ред', help_text='По-малкото число се показва първо')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Слайд на началната страница'
        verbose_name_plural = 'Слайдове на началната страница'
        ordering = ['order', '-created_at']

    def __str__(self):
        return self.alt_text or f'Слайд {self.pk}'
