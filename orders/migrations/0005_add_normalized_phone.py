from django.db import migrations, models


def forward(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    # Backfill: normalize existing customer_phone into customer_phone_normalized
    for order in Order.objects.all():
        if order.customer_phone:
            from orders.utils import normalize_phone_mw
            norm = normalize_phone_mw(order.customer_phone)
            if norm:
                order.customer_phone_normalized = norm
                order.save(update_fields=['customer_phone_normalized'])
    # Also normalize customer_email to lowercase
    for order in Order.objects.all():
        if order.customer_email:
            order.customer_email = order.customer_email.lower()
            order.save(update_fields=['customer_email'])


def backward(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    # Can't really reverse this safely, set to null
    for order in Order.objects.all():
        order.customer_phone_normalized = None
        order.save(update_fields=['customer_phone_normalized'])


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0004_phase3_reservation_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='order',
            name='customer_phone_normalized',
            field=models.CharField(
                blank=True,
                default='',
                max_length=15,
                db_index=True,
                verbose_name='normalized phone number',
                help_text='Canonical form +265XXXXXXXXX',
            ),
        ),
        migrations.RunPython(forward, backward),
    ]
