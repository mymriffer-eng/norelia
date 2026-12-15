"""Public lookups used by the checkout (settlements and Speedy offices)"""
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from . import speedy

RATE_LIMIT = 60       # requests per IP
RATE_WINDOW = 60      # seconds
CACHE_TTL = 60 * 60 * 6


def _limited(request):
    key = f'shipping-rate:{request.META.get("REMOTE_ADDR", "")}'
    cache.add(key, 0, RATE_WINDOW)
    try:
        count = cache.incr(key)
    except ValueError:
        return False
    return count > RATE_LIMIT


def _lookup(request, cache_key, loader):
    if _limited(request):
        return JsonResponse({'error': 'Твърде много заявки. Опитайте след малко.'}, status=429)
    results = cache.get(cache_key)
    if results is None:
        try:
            results = loader()
        except speedy.SpeedyError:
            return JsonResponse({'error': 'Списъкът временно не е достъпен.'}, status=503)
        cache.set(cache_key, results, CACHE_TTL)
    return JsonResponse({'results': results})


@require_GET
def price(request):
    """Courier price for the cart in the session (free above the threshold)"""
    from apps.shop.models import Product
    from apps.shop.views import get_cart

    total = Decimal('0')
    for product_id, quantity in get_cart(request).items():
        product = Product.objects.filter(id=product_id, is_active=True).first()
        if product:
            total += product.price * quantity
    if not total:
        return JsonResponse({'results': []})
    if total > settings.FREE_SHIPPING_THRESHOLD:
        return JsonResponse({'free': True})

    delivery_type = 'office' if request.GET.get('type') == 'office' else 'address'
    try:
        site_id = int(request.GET.get('site') or 0)
        office_id = int(request.GET.get('office') or 0)
    except ValueError:
        return JsonResponse({'error': 'Невалидна заявка.'}, status=400)

    if _limited(request):
        return JsonResponse({'error': 'Твърде много заявки. Опитайте след малко.'}, status=429)
    dropoff = (speedy._sender() or {}).get('dropoffOfficeId', 0)
    key = f'speedy-price:{dropoff}:{delivery_type}:{office_id if delivery_type == "office" else site_id}:{total}'
    amount = cache.get(key)
    if amount is None:
        try:
            amount = speedy.calculate_price(delivery_type, site_id, office_id, total)
        except speedy.SpeedyError:
            return JsonResponse({'error': 'Цената не може да бъде изчислена.'}, status=503)
        cache.set(key, amount, CACHE_TTL)
    return JsonResponse({'free': False, 'price': f'{amount:.2f}'})


@require_GET
def sites(request):
    name = request.GET.get('q', '').strip()[:50]
    if len(name) < 2:
        return JsonResponse({'results': []})
    return _lookup(request, f'speedy-sites:{name.lower()}', lambda: speedy.find_sites(name))


@require_GET
def offices(request):
    try:
        site_id = int(request.GET.get('site', ''))
    except ValueError:
        return JsonResponse({'results': []})
    return _lookup(request, f'speedy-offices:{site_id}', lambda: speedy.find_offices(site_id))
