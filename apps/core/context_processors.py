from django.conf import settings

from .models import SiteSettings


def company_info(site):
    """Legal entity details shown on the site (footer, policies, contact page)."""
    return {
        'name': (site.company_name if site and site.company_name else '') or 'Norelia',
        'vat': site.company_vat if site else '',
        'vat_number': site.vat_number if site else '',
        'address': ((site.company_address or site.address) if site else ''),
    }


def analytics(request):
    """GA4 e-commerce events queued for this page (see apps/core/analytics.py)"""
    events = list(getattr(request, 'ga_events', []))
    if 'ga_events' in request.session:
        events = request.session.pop('ga_events') + events
    return {'ga_events': events}


def site_settings(request):
    """
    Add site settings to all templates context
    """
    try:
        settings_obj = SiteSettings.objects.first()
    except SiteSettings.DoesNotExist:
        settings_obj = None
    
    return {
        'site_settings': settings_obj,
        'company': company_info(settings_obj),
        'contact_phone': settings.CONTACT_PHONE,
        'contact_email': settings.CONTACT_EMAIL,
        'free_shipping_threshold': settings.FREE_SHIPPING_THRESHOLD,
        'google_site_verification': settings.GOOGLE_SITE_VERIFICATION,
        'google_tag_manager_id': settings.GOOGLE_TAG_MANAGER_ID,
        'meta_pixel_id': settings.META_PIXEL_ID,
        'meta_domain_verification': settings.META_DOMAIN_VERIFICATION,
    }
