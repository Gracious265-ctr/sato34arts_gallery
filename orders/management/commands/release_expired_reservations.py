from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.conf import settings

from orders.models import Order


class Command(BaseCommand):
    help = 'Cancel unpaid orders past reservation expiry and make reserved artworks available again.'

    def add_arguments(self, parser):
        parser.add_argument('--minutes', type=int, default=None, help='Reservation age in minutes (defaults to ORDER_RESERVATION_MINUTES setting).')
        parser.add_argument('--dry-run', action='store_true', help='Show what would change without writing.')

    def handle(self, *args, **options):
        minutes = options['minutes'] if options['minutes'] is not None else getattr(settings, 'ORDER_RESERVATION_MINUTES', 60)
        cutoff = timezone.now() - timedelta(minutes=minutes)
        qs = Order.objects.filter(
            status__in=['pending', 'processing'],
        ).filter(
            # Support both legacy rows (no reservation_expires_at) and new rows.
            # Legacy: created_at before cutoff. New: reservation_expires_at before now.
            # We'll evaluate precisely per order under lock.
            created_at__lt=cutoff
        ) | Order.objects.filter(status__in=['pending', 'processing'], reservation_expires_at__lt=timezone.now())
        qs = qs.distinct().order_by('id')

        released_orders = 0
        released_artworks = 0
        now = timezone.now()

        for order in qs:
            if options['dry_run']:
                # Read-only estimate
                payment = getattr(order, 'payment', None)
                expired = (order.reservation_expires_at <= now) if order.reservation_expires_at else (order.created_at < cutoff)
                if expired and not (payment and payment.status == 'paid') and order.status in ('pending', 'processing'):
                    self.stdout.write(f"Would release order {order.order_number} (id={order.pk})")
                    released_orders += 1
                continue

            with transaction.atomic():
                locked_order = (
                    Order.objects.select_for_update()
                    .filter(pk=order.pk)
                    .first()
                )
                if not locked_order:
                    continue
                if locked_order.status not in ('pending', 'processing'):
                    continue
                if locked_order.reservation_released_at:
                    continue

                expired = (
                    (locked_order.reservation_expires_at <= now)
                    if locked_order.reservation_expires_at
                    else (locked_order.created_at < cutoff)
                )
                if not expired:
                    continue

                locked_payment = getattr(locked_order, 'payment', None)
                if locked_payment and locked_payment.status == 'paid':
                    continue

                # Release reserved artworks (idempotent).
                for item in locked_order.items.select_for_update().select_related('artwork').all():
                    art = item.artwork
                    if art.availability == 'reserved':
                        art.availability = 'available'
                        if art.publication != 'archived':
                            art.publication = 'published'
                        art.save(update_fields=['availability', 'publication', 'updated_at'])
                        released_artworks += 1

                old_status = locked_order.status
                locked_order.status = 'cancelled'
                locked_order.reservation_released_at = now
                locked_order.save(update_fields=['status', 'reservation_released_at', 'updated_at'])

                if locked_payment and locked_payment.status in ('pending', 'initiated'):
                    old_pay = locked_payment.status
                    locked_payment.status = 'cancelled'
                    locked_payment.save(update_fields=['status', 'updated_at'])
                    try:
                        from system_audit.utils import log_audit
                        log_audit(request=None, user=None, action='payment_status', instance=locked_payment,
                                  changed_field='status', old_value=old_pay, new_value='cancelled',
                                  object_repr=f'Payment #{locked_payment.pk} (Order {locked_order.order_number})')
                    except Exception:
                        pass

                try:
                    from system_audit.utils import log_audit
                    log_audit(request=None, user=None, action='order_status', instance=locked_order,
                              changed_field='status', old_value=old_status, new_value='cancelled',
                              object_repr=f'Order {locked_order.order_number} (reservation expired)')
                except Exception:
                    pass

                released_orders += 1

        self.stdout.write(self.style.SUCCESS(
            f"Expired reservation sweep complete. Orders released: {released_orders}. Artworks released: {released_artworks}. Cutoff: {cutoff.isoformat()}"
        ))
