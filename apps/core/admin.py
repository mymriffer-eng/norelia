from django.contrib import admin
from django.utils.html import format_html
from .models import SiteSettings, Newsletter, Testimonial, HeroSlide


@admin.register(HeroSlide)
class HeroSlideAdmin(admin.ModelAdmin):
    list_display = ['preview', 'alt_text', 'order', 'is_active']
    list_editable = ['order', 'is_active']
    list_display_links = ['preview', 'alt_text']

    @admin.display(description='Снимка')
    def preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="height:60px;border-radius:4px;">', obj.image.url)
        return '-'


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ('Site Information', {
            'fields': ('site_name', 'site_description')
        }),
        ('Contact Details', {
            'fields': ('phone', 'email', 'address')
        }),
        ('Social Media', {
            'fields': ('facebook_url', 'instagram_url')
        }),
        ('Business Information', {
            'fields': ('company_name', 'company_vat', 'company_vat_number', 'company_address')
        }),
        ('Банкова сметка (показва се във фактури с банков превод)', {
            'fields': ('bank_name', 'bank_iban', 'bank_bic')
        }),
        ('SEO', {
            'fields': ('meta_keywords',)
        }),
        ('Shop Settings', {
            'fields': ('free_shipping_threshold',)
        }),
        ('Спиди', {
            'fields': ('speedy_dropoff_office_id',)
        }),
        ('Коледна украса', {
            'fields': ('christmas_theme',)
        }),
    )
    
    def has_add_permission(self, request):
        # Only allow one instance
        return not SiteSettings.objects.exists()
    
    def has_delete_permission(self, request, obj=None):
        # Prevent deletion
        return False


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ['email', 'subscribed_at', 'is_active', 'is_confirmed', 'confirmed_at']
    list_filter = ['is_active', 'is_confirmed', 'subscribed_at']
    search_fields = ['email']
    readonly_fields = ['subscribed_at', 'confirmed_at']
    # date_hierarchy is intentionally omitted because MySQL/MariaDB without timezone tables
    # can raise "Database returned an invalid datetime value" when the admin tries to group by date.


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ['name', 'rating', 'is_active', 'order', 'created_at']
    list_filter = ['is_active', 'rating']
    search_fields = ['name', 'text']
    list_editable = ['is_active', 'order']
    date_hierarchy = 'created_at'
