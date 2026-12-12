from django.db import migrations


def create_singleton(apps, schema_editor):
    GalleryProfile = apps.get_model('gallery', 'GalleryProfile')
    GalleryProfile.objects.get_or_create(
        pk=1,
        defaults={'brand_name': 'Sat34Arts Gallery'},
    )


def remove_singleton(apps, schema_editor):
    GalleryProfile = apps.get_model('gallery', 'GalleryProfile')
    GalleryProfile.objects.filter(pk=1).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('gallery', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_singleton, remove_singleton),
    ]
