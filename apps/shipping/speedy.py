"""Client for the Speedy web API (https://api.speedy.bg/web-api.html)"""
import re
from decimal import Decimal

import requests
from django.conf import settings

from apps.invoices.models import split_vat

COUNTRY_BG = 100
TIMEOUT = 30


class SpeedyError(Exception):
    """Speedy rejected the request or could not be reached"""


def _auth():
    if not settings.SPEEDY_USERNAME or not settings.SPEEDY_PASSWORD:
        raise SpeedyError('Липсват SPEEDY_USERNAME / SPEEDY_PASSWORD в .env файла.')
    return {
        'userName': settings.SPEEDY_USERNAME,
        'password': settings.SPEEDY_PASSWORD,
        'language': 'BG',
    }


def _error_text(error):
    text = error.get('message') or 'Неизвестна грешка'
    if error.get('component'):
        text += f' ({error["component"]})'
    return text


def _post(path, **body):
    try:
        response = requests.post(
            settings.SPEEDY_API_URL + path, json={**_auth(), **body}, timeout=TIMEOUT
        )
    except requests.RequestException as exc:
        raise SpeedyError(f'Няма връзка със Спиди: {exc.__class__.__name__}') from exc
    return response


def call(path, **body):
    """POST a JSON request and return the decoded response, raising SpeedyError on API errors"""
    response = _post(path, **body)
    try:
        data = response.json()
    except ValueError as exc:
        raise SpeedyError(f'Неочакван отговор от Спиди (HTTP {response.status_code})') from exc
    if isinstance(data, dict) and data.get('error'):
        raise SpeedyError(_error_text(data['error']))
    return data


def find_sites(name):
    """Settlements matching a name (Speedy returns at most 10)"""
    data = call('/location/site', countryId=COUNTRY_BG, name=name)
    results = []
    for site in data.get('sites', []):
        parts = [site.get('municipality'), site.get('region')]
        label = f'{site.get("type", "")} {site["name"]}'.strip()
        extra = ', '.join(p for p in parts if p)
        results.append({
            'id': site['id'],
            'name': f'{site.get("type", "")} {site["name"]}'.strip(),
            'label': f'{label} ({extra})' if extra else label,
        })
    return results


def find_offices(site_id):
    """Speedy offices and lockers in a settlement"""
    data = call('/location/office', countryId=COUNTRY_BG, siteId=int(site_id))
    results = []
    for office in data.get('offices', []):
        address = (office.get('address') or {}).get('fullAddressString', '')
        kind = 'Автомат' if office.get('type') == 'APT' else 'Офис'
        results.append({
            'id': office['id'],
            'name': office['name'],
            'label': f'{kind}: {office["name"]} - {address}'.strip(' -'),
        })
    return results


def normalize_phone(phone):
    """Speedy accepts digits only, optionally with a leading + (0xxx or +359xxx)"""
    digits = re.sub(r'[^\d+]', '', phone or '')
    if digits.startswith('00'):
        digits = '+' + digits[2:]
    elif digits.startswith('359'):
        digits = '+' + digits
    elif digits and digits[0] not in '0+':
        digits = '0' + digits
    return digits[:20]


def fiscal_receipt_items(order):
    """COD fiscal receipt lines: Speedy issues the receipt on behalf of the company"""
    rows = [
        (item.product_name, item.subtotal)
        for item in order.items.all()
    ]
    if order.shipping_cost and order.shipping_cost > 0:
        rows.append(('Доставка', order.shipping_cost))
    items = []
    for name, gross in rows:
        net, _ = split_vat(gross)
        items.append({
            'description': name[:50],
            'vatGroup': settings.SPEEDY_VAT_GROUP,
            'amount': float(net),
            'amountWithVat': float(Decimal(gross)),
        })
    return items


def build_shipment(order, delivery_type, site_id=None, office_id=None, weight=None, courier_payer='recipient'):
    """CreateShipmentRequest body (without credentials) for an order"""
    person = f'{order.first_name} {order.last_name}'.strip()
    recipient = {
        'phone1': {'number': normalize_phone(order.phone)},
        'privatePerson': not order.is_company,
    }
    if order.is_company and order.company_name:
        recipient['clientName'] = order.company_name[:60]
        recipient['contactName'] = person[:60]
    else:
        recipient['privatePerson'] = True
        recipient['clientName'] = person[:60]
    if order.email:
        recipient['email'] = order.email[:255]

    if delivery_type == 'office':
        if not office_id:
            raise SpeedyError('Изберете офис на Спиди.')
        recipient['pickupOfficeId'] = int(office_id)
    else:
        if not site_id:
            raise SpeedyError('Изберете населено място.')
        recipient['address'] = {
            'countryId': COUNTRY_BG,
            'siteId': int(site_id),
            'addressNote': re.sub(r'\s+', ' ', order.address).strip()[:200],
        }

    weight = float(weight or settings.SPEEDY_DEFAULT_WEIGHT)
    sender = _sender()
    return {
        'recipient': recipient,
        **({'sender': sender} if sender else {}),
        'service': {
            'serviceId': settings.SPEEDY_SERVICE_ID,
            'autoAdjustPickupDate': True,
            'additionalServices': {
                'cod': {
                    'amount': float(order.total),
                    'processingType': 'CASH',
                    'fiscalReceiptItems': fiscal_receipt_items(order),
                },
            },
        },
        'content': {
            'parcelsCount': 1,
            'totalWeight': weight,
            'contents': 'Козметика',
            'package': 'Кашон',
        },
        'payment': {
            'courierServicePayer': 'SENDER' if courier_payer == 'sender' else 'RECIPIENT',
        },
        'ref1': order.order_number[:30],
    }


def _sender():
    """Sender block: hand the parcel over in a Speedy office instead of pickup from the address"""
    from apps.core.models import SiteSettings
    site = SiteSettings.objects.first()
    office_id = site.speedy_dropoff_office_id if site else None
    return {'dropoffOfficeId': office_id} if office_id else None


def calculate_price(delivery_type, site_id, office_id, cod_amount, weight=None, courier_payer='recipient'):
    """Courier price with VAT (Decimal) for a COD parcel"""
    if delivery_type == 'office':
        if not office_id:
            raise SpeedyError('Изберете офис на Спиди.')
        recipient = {'privatePerson': True, 'pickupOfficeId': int(office_id)}
    else:
        if not site_id:
            raise SpeedyError('Изберете населено място.')
        recipient = {
            'privatePerson': True,
            'addressLocation': {'countryId': COUNTRY_BG, 'siteId': int(site_id)},
        }
    sender = _sender()
    data = call(
        '/calculate',
        recipient=recipient,
        **({'sender': sender} if sender else {}),
        service={
            'serviceIds': [settings.SPEEDY_SERVICE_ID],
            'autoAdjustPickupDate': True,
            'additionalServices': {
                'cod': {'amount': float(cod_amount), 'processingType': 'CASH'},
            },
        },
        content={
            'parcelsCount': 1,
            'totalWeight': float(weight or settings.SPEEDY_DEFAULT_WEIGHT),
        },
        payment={'courierServicePayer': 'SENDER' if courier_payer == 'sender' else 'RECIPIENT'},
    )
    calculations = data.get('calculations') or []
    if not calculations or 'price' not in calculations[0]:
        error = (calculations[0].get('error') if calculations else None) or {}
        raise SpeedyError(error.get('message') or 'Цената не може да бъде изчислена.')
    return Decimal(str(calculations[0]['price']['total']))


def validate_shipment(body):
    """Ask Speedy to validate a shipment request without creating it"""
    call('/validation/shipment', **body)


def create_shipment(body):
    """Create the shipment; returns Speedy's CreateShipmentResponse"""
    return call('/shipment', **body)


def print_label(shipment_id, paper_size='A6'):
    """PDF bytes of the waybill"""
    response = _post(
        '/print',
        format='pdf',
        paperSize=paper_size,
        parcels=[{'parcel': {'id': shipment_id}}],
    )
    if response.headers.get('Content-Type', '').startswith('application/pdf') and response.content:
        return response.content
    try:
        raise SpeedyError(_error_text(response.json().get('error', {})))
    except ValueError as exc:
        raise SpeedyError('Неуспешно изтегляне на товарителницата.') from exc


def cancel_shipment(shipment_id, comment='Анулирана от магазина'):
    call('/shipment/cancel', shipmentId=shipment_id, comment=comment)
