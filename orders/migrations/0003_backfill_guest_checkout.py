import secrets
from django.db import migrations


def backfill_orders(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    for order in Order.objects.all().select_related('user'):
        changed = False
        if not order.access_token:
            # unique enough; collisions extremely unlikely
            token = secrets.token_urlsafe(32)
            while Order.objects.filter(access_token=token).exclude(pk=order.pk).exists():
                token = secrets.token_urlsafe(32)
            order.access_token = token
            changed = True
        if not order.order_number:
            base = f"SATO-{order.created_at.strftime('%Y%m%d') if order.created_at else 'LEGACY'}-{order.pk:06d}"
            number = base
            suffix = 1
            while Order.objects.filter(order_number=number).exclude(pk=order.pk).exists():
                suffix += 1
                number = f"{base}-{suffix}"
            order.order_number = number
            changed = True
        if order.user_id:
            user = order.user
            if not order.customer_email:
                order.customer_email = (getattr(user, 'email', '') or '')[:254]
                changed = True
            if not order.customer_name:
                first = (getattr(user, 'first_name', '') or '').strip()
                last = (getattr(user, 'last_name', '') or '').strip()
                full = f"{first} {last}".strip()
                order.customer_name = (full or getattr(user, 'username', '') or order.customer_email)[:150]
                changed = True
            if not order.customer_phone:
                order.customer_phone = (getattr(user, 'phone_number', '') or '')[:30]
                changed = True
        else:
            # guest legacy rows (shouldn't exist pre-feature) - keep non-null safe defaults
            if not order.customer_name:
                order.customer_name = 'Guest Customer'
                changed = True
            if not order.customer_email:
                order.customer_email = f'guest-order-{order.pk}@example.invalid'
                changed = True
            if not order.customer_phone:
                order.customer_phone = ''
                changed = True
        if changed:
            order.save(update_fields=['access_token', 'order_number', 'customer_email', 'customer_name', 'customer_phone'])


def backfill_order_items(apps, schema_editor):
    OrderItem = apps.get_model('orders', 'OrderItem')
    for item in OrderItem.objects.select_related('artwork').all():
        changed = False
        art = item.artwork
        if not item.artwork_title:
            item.artwork_title = (getattr(art, 'title', '') or '')[:200]
            changed = True
        if not item.artwork_reference:
            item.artwork_reference = (getattr(art, 'reference_code', '') or '')[:20]
            changed = True
        if changed:
            item.save(update_fields=['artwork_title', 'artwork_reference'])


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0002_guest_checkout_fields'),
        ('accounts', '0002_customuser_phone_number_customeraddress'),
    ]

    operations = [
        migrations.RunPython(backfill_orders, migrations.RunPython.noop),
        migrations.RunPython(backfill_order_items, migrations.RunPython.noop),
    ]
