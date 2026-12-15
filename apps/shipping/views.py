"""Public lookups used by the checkout (settlements and Speedy offices)"""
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
