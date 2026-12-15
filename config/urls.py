"""
URL configuration for Norelia project.
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as media_serve
from django.contrib.sitemaps.views import sitemap
import environ
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env()
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))
ADMIN_URL = env('ADMIN_URL', default='admin/')

from apps.shop.sitemaps import ProductSitemap, CategorySitemap, StaticViewSitemap

# Sitemaps
sitemaps = {
    'static': StaticViewSitemap,
    'products': ProductSitemap,
    'categories': CategorySitemap,
}

urlpatterns = [
    # Admin
    path(ADMIN_URL, admin.site.urls),
    
    # Apps
    path('', include('apps.core.urls')),
    path('accounts/', include('apps.accounts.urls')),
    path('', include('apps.shop.urls')),
    path('orders/', include('apps.orders.urls')),
    path('invoices/', include('apps.invoices.urls')),
    path('shipping/', include('apps.shipping.urls')),
    
    # Django Allauth
    path('accounts/', include('allauth.urls')),
    
    # Sitemap
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
]

# Admin site customization
admin.site.site_header = "Norelia Administration"
admin.site.site_title = "Norelia Admin"
admin.site.index_title = "Welcome to Norelia Admin Panel"

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
else:
    # Production (Passenger has no web-server rule for /media/): serve uploads via Django
    urlpatterns += [
        re_path(
            r'^%s(?P<path>.*)$' % settings.MEDIA_URL.lstrip('/'),
            media_serve,
            {'document_root': settings.MEDIA_ROOT},
        ),
    ]
