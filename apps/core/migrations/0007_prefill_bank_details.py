from django.db import migrations

BANK_NAME = 'Първа инвестиционна банка'
BANK_IBAN = 'BG21FINV915010E0643057'
BANK_BIC = 'FINVBGSF'


def prefill_bank_details(apps, schema_editor):
    SiteSettings = apps.get_model('core', 'SiteSettings')
    for site in SiteSettings.objects.all():
        if not (site.bank_iban or site.bank_bic or site.bank_name):
            site.bank_name = BANK_NAME
            site.bank_iban = BANK_IBAN
            site.bank_bic = BANK_BIC
            site.save(update_fields=['bank_name', 'bank_iban', 'bank_bic'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_sitesettings_bank_bic_sitesettings_bank_iban_and_more'),
    ]

    operations = [
        migrations.RunPython(prefill_bank_details, migrations.RunPython.noop),
    ]
