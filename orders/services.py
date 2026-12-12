from django.db import transaction
from django.utils import timezone

from artworks.models import Artwork
from system_audit.utils import log_audit


class OrderActionError(Exception):
    pass


def cancel_order(*, order, reason, actor=None, request=None):
    """Cancel an undelivered, unpaid order and release its reservations."""
    from .models import Order, OrderItem

    reason = (reason or '').strip()
    if len(reason) < 5:
        raise OrderActionError('A cancellation reason is required.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status in ('cancelled', 'refunded'):
            raise OrderActionError('This order is already cancelled or refunded.')

        payment = getattr(order, 'payment', None)
        if payment is not None and payment.status == 'paid':
            raise OrderActionError('A paid order cannot be cancelled.')

        delivery = getattr(order, 'delivery', None)
        if delivery is not None and delivery.status in ('shipped', 'out_for_delivery', 'delivered'):
            raise OrderActionError('This order has already shipped and can no longer be cancelled.')

        released = []
        items = list(OrderItem.objects.filter(order=order).values_list('artwork_id', flat=True))
        for artwork_id in items:
            art = Artwork.objects.select_for_update().get(pk=artwork_id)
            other_active = OrderItem.objects.filter(artwork_id=artwork_id).exclude(
                order=order
            ).exclude(order__status__in=['cancelled', 'refunded']).exists()
            if not other_active and art.availability == 'reserved':
                art.availability = 'available'
                art.save(update_fields=['availability', 'updated_at'])
                released.append(art.reference_code)

        order.status = 'cancelled'
        order.reservation_released_at = timezone.now()
        order.save(update_fields=['status', 'reservation_released_at', 'updated_at'])

        if delivery is not None and delivery.status not in ('delivered', 'cancelled'):
            from deliveries.models import DeliveryStatusHistory
            previous = delivery.status
            delivery.status = 'cancelled'
            delivery.save(update_fields=['status', 'updated_at'])
            DeliveryStatusHistory.objects.create(
                delivery=delivery, previous_status=previous, new_status='cancelled',
                changed_by=actor, notes=f'Order cancelled: {reason}',
            )

        if payment is not None and payment.status in ('pending', 'initiated'):
            payment.status = 'cancelled'
            payment.save(update_fields=['status', 'updated_at'])

        log_audit(
            request=request, user=actor, action='order_cancelled', instance=order,
            changed_field='status', old_value='', new_value='cancelled',
            object_repr=f'Order {order.order_number} cancelled: {reason}'[:200],
        )
        if released:
            order._released_references = released
    return order


def add_order_note(*, order, note, actor=None, request=None):
    """Store an internal note as an audit entry (never shown to customers)."""
    note = (note or '').strip()
    if len(note) < 2:
        raise OrderActionError('Write a note before saving.')
    log_audit(
        request=request, user=actor, action='order_note', instance=order,
        changed_field='internal_note', new_value=note,
        object_repr=f'Order {order.order_number}',
    )
