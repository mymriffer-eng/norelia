from django.contrib import messages
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import format_html

from apps.orders.models import Order

from . import speedy
from .forms import WaybillForm
from .models import Shipment


def default_payer(order):
    """Free shipping (over the threshold) is paid by the shop, otherwise by the customer"""
    return 'sender' if order.has_free_shipping else 'recipient'


def _order_or_404(admin_site, request, order_id, modeladmin):
    order = get_object_or_404(Order, pk=order_id)
    if not modeladmin.has_change_permission(request, order):
        raise Http404
    return order


def waybill_create(modeladmin, request, order_id):
    order = _order_or_404(modeladmin.admin_site, request, order_id, modeladmin)
    change_url = reverse('admin:orders_order_change', args=[order.pk])
    if hasattr(order, 'shipment'):
        messages.info(request, 'Поръчката вече има товарителница.')
        return redirect(change_url)
    if order.status == 'cancelled':
        messages.error(request, 'Поръчката е отказана.')
        return redirect(change_url)

    if request.method == 'POST':
        form = WaybillForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            try:
                body = speedy.build_shipment(
                    order, cd['delivery_type'], cd['site_id'], cd['office_id'],
                    cd['weight'], cd['courier_payer'],
                )
                result = speedy.create_shipment(body)
            except speedy.SpeedyError as exc:
                form.add_error(None, f'Спиди: {exc}')
            else:
                price = (result.get('price') or {}).get('total')
                Shipment.objects.create(
                    order=order,
                    courier='speedy',
                    delivery_type=cd['delivery_type'],
                    site_id=cd['site_id'],
                    site_name=cd['site_name'],
                    office_id=cd['office_id'],
                    office_name=cd['office_name'],
                    weight=cd['weight'],
                    courier_payer=cd['courier_payer'],
                    cod_amount=order.total,
                    shipment_number=str(result['id']),
                    courier_price=price,
                    pickup_date=result.get('pickupDate'),
                )
                messages.success(
                    request,
                    f'Товарителница {result["id"]} е създадена. Спиди издава касовата бележка при наложения платеж.',
                )
                return redirect(change_url)
    else:
        form = WaybillForm(initial={
            'courier_payer': default_payer(order),
            'delivery_type': order.delivery_type,
            'site_id': order.courier_site_id,
            'site_name': order.city if order.courier_site_id else '',
            'office_id': order.courier_office_id,
            'office_name': order.courier_office_name,
        })

    context = {
        **modeladmin.admin_site.each_context(request),
        'title': f'Товарителница за {order.order_number}',
        'order': order,
        'form': form,
        'opts': Order._meta,
        'change_url': change_url,
        'sites_url': reverse('admin:orders_order_waybill_sites'),
        'offices_url': reverse('admin:orders_order_waybill_offices'),
    }
    return render(request, 'admin/shipping/waybill_form.html', context)


def lookup_sites(modeladmin, request):
    if not modeladmin.has_view_permission(request):
        raise Http404
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'results': []})
    try:
        return JsonResponse({'results': speedy.find_sites(query)})
    except speedy.SpeedyError as exc:
        return JsonResponse({'results': [], 'error': str(exc)})


def lookup_offices(modeladmin, request):
    if not modeladmin.has_view_permission(request):
        raise Http404
    try:
        site_id = int(request.GET.get('site', ''))
    except ValueError:
        return JsonResponse({'results': []})
    try:
        return JsonResponse({'results': speedy.find_offices(site_id)})
    except speedy.SpeedyError as exc:
        return JsonResponse({'results': [], 'error': str(exc)})


def waybill_pdf(modeladmin, request, order_id):
    order = _order_or_404(modeladmin.admin_site, request, order_id, modeladmin)
    shipment = getattr(order, 'shipment', None)
    if not shipment:
        raise Http404
    try:
        pdf = speedy.print_label(shipment.shipment_number)
    except speedy.SpeedyError as exc:
        messages.error(request, f'Спиди: {exc}')
        return redirect(reverse('admin:orders_order_change', args=[order.pk]))
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="speedy-{shipment.shipment_number}.pdf"'
    return response


def waybill_box(order):
    """HTML for the 'Товарителница' block on the order admin page"""
    shipment = getattr(order, 'shipment', None)
    if not shipment:
        if order.status == 'cancelled':
            return 'Поръчката е отказана.'
        return format_html(
            '<a class="button" href="{}">Създай товарителница (Спиди)</a>',
            reverse('admin:orders_order_waybill_create', args=[order.pk]),
        )
    where = shipment.office_name if shipment.delivery_type == 'office' else shipment.site_name
    price = f', цена на куриера {shipment.courier_price} €' if shipment.courier_price is not None else ''
    return format_html(
        '<strong>{}</strong> &middot; {} &middot; {} &middot; наложен платеж {} €{}<br><br>'
        '<a class="button" href="{}" target="_blank">Разпечатай</a>',
        shipment.shipment_number,
        shipment.get_delivery_type_display(),
        where,
        shipment.cod_amount,
        price,
        reverse('admin:orders_order_waybill_pdf', args=[order.pk]),
    )
