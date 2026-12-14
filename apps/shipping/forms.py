from django import forms
from django.conf import settings

from .models import Shipment


class WaybillForm(forms.Form):
    delivery_type = forms.ChoiceField(choices=Shipment.DELIVERY_CHOICES, initial='address', label='Доставка')
    site_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    site_name = forms.CharField(required=False, widget=forms.HiddenInput)
    office_id = forms.IntegerField(required=False, widget=forms.HiddenInput)
    office_name = forms.CharField(required=False, widget=forms.HiddenInput)
    weight = forms.DecimalField(
        min_value=0.1, max_value=50, decimal_places=2, initial=settings.SPEEDY_DEFAULT_WEIGHT, label='Тегло (кг)'
    )
    courier_payer = forms.ChoiceField(choices=Shipment.PAYER_CHOICES, label='Плаща доставката')

    def clean(self):
        data = super().clean()
        if data.get('delivery_type') == 'office':
            if not data.get('office_id'):
                self.add_error(None, 'Изберете офис.')
        elif not data.get('site_id'):
            self.add_error(None, 'Изберете населено място от списъка.')
        return data
