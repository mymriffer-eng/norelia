"""
Helpers that build GA4 e-commerce events for the Google Tag Manager dataLayer.

Events are rendered as JSON (json_script in base.html), so numbers always use a
decimal point regardless of the Bulgarian locale.
"""
from decimal import Decimal

CURRENCY = 'EUR'


def _num(value):
    return float(round(Decimal(str(value)), 2))


def product_item(product, quantity=1, price=None):
    item = {
        'item_id': product.sku,
        'item_name': product.name,
        'price': _num(product.price if price is None else price),
        'quantity': int(quantity),
    }
    if product.brand:
        item['item_brand'] = product.brand
    if product.category_id:
        item['item_category'] = product.category.name
    return item


def _ecommerce_event(name, items, value, **extra):
    return {
        'event': name,
        'ecommerce': {'currency': CURRENCY, 'value': _num(value), 'items': items, **extra},
    }


def view_item_event(product):
    return _ecommerce_event('view_item', [product_item(product)], product.price)


def add_to_cart_event(product, quantity):
    return _ecommerce_event(
        'add_to_cart', [product_item(product, quantity)], product.price * quantity
    )


def begin_checkout_event(cart_items, total):
    items = [product_item(row['product'], row['quantity']) for row in cart_items]
    return _ecommerce_event('begin_checkout', items, total)


def purchase_event(order):
    items = [
        {
            'item_id': row.product_sku,
            'item_name': row.product_name,
            'price': _num(row.price),
            'quantity': row.quantity,
        }
        for row in order.items.all()
    ]
    event = _ecommerce_event(
        'purchase', items, order.total,
        transaction_id=order.order_number,
        shipping=_num(order.shipping_cost),
    )
    # Top-level copies keep the existing GTM variables (transaction_id, value, currency) working
    event.update(
        transaction_id=order.order_number,
        value=_num(order.total),
        currency=CURRENCY,
    )
    return event


def push_now(request, event):
    """Send the event with the page that is rendered in this request"""
    request.ga_events = getattr(request, 'ga_events', []) + [event]


def push_next(request, event):
    """Send the event with the next rendered page (after a redirect)"""
    request.session['ga_events'] = request.session.get('ga_events', []) + [event]
