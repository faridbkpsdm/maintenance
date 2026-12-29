from django.db import migrations
from pages.defaults import get_default_sites_payload


def seed_sites(apps, schema_editor):
    MaintenanceSite = apps.get_model('pages', 'MaintenanceSite')
    for payload in get_default_sites_payload():
        MaintenanceSite.objects.update_or_create(
            domain=payload['domain'],
            defaults=payload,
        )


def unseed_sites(apps, schema_editor):
    MaintenanceSite = apps.get_model('pages', 'MaintenanceSite')
    MaintenanceSite.objects.filter(
        domain__in=['webinar.bkpsdmpamekasan.id', 'mutasi.bkpsdmpamekasan.id']
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('pages', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_sites, reverse_code=unseed_sites),
    ]
