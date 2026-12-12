from django.db import transaction
from django.utils import timezone

from system_audit.utils import log_audit

from .models import Delivery, DeliveryStatusHistory

# Allowed delivery status transitions (unchanged business rules).
ALLOWED_TRANSITIONS = {
    'pending': {'processing', 'shipped', 'cancelled', 'exception'},
    'processing': {'shipped', 'out_for_delivery', 'delivered', 'cancelled', 'exception'},
    'shipped': {'out_for_delivery', 'delivered', 'exception'},
    'out_for_delivery': {'delivered', 'exception'},
    'exception': {'processing', 'shipped', 'out_for_delivery', 'cancelled'},
    'delivered': set(),
    'cancelled': set(),
}

ORDER_STATUS_MAP = {
    'pending': 'pending',
    'processing': 'processing',
    'shipped': 'shipped',
    'out_for_delivery': 'shipped',
    'delivered': 'delivered',
    'exception': 'processing',
    'cancelled': 'cancelled',
}


class DeliveryTransitionError(Exception):
    pass


def update_delivery_status(*, order, new_status, note='', actor=None, request=None):
    """Apply a validated delivery transition, history, order sync and audit.

    Returns the (possibly created) Delivery. Raises DeliveryTransitionError
    for an invalid transition or an unknown status.
    """
    valid = set(dict(Delivery.STATUS_CHOICES).keys())
    if new_status not in valid:
        raise DeliveryTransitionError('Invalid status value.')

    with transaction.atomic():
        order = order.__class__.objects.select_for_update().get(pk=order.pk)
        delivery, _ = Delivery.objects.select_for_update().get_or_create(order=order)
        old_status = delivery.status

        if old_status == new_status:
            raise DeliveryTransitionError('Delivery status is unchanged.')
        if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
            raise DeliveryTransitionError(
                f'Invalid delivery status transition: {old_status} -> {new_status}.'
            )

        delivery.status = new_status
        update_fields = ['status', 'updated_at']
        if new_status == 'shipped' and not delivery.shipped_at:
            delivery.shipped_at = timezone.now()
            update_fields.append('shipped_at')
        if new_status == 'delivered' and not delivery.delivered_at:
            delivery.delivered_at = timezone.now()
            update_fields.append('delivered_at')
        delivery.save(update_fields=update_fields)

        DeliveryStatusHistory.objects.create(
            delivery=delivery,
            previous_status=old_status,
            new_status=new_status,
            changed_by=actor,
            notes=note,
        )

        mapped_order_status = ORDER_STATUS_MAP.get(new_status)
        order_changed = bool(mapped_order_status and order.status != mapped_order_status)
        if order_changed:
            order.status = mapped_order_status
            order.save(update_fields=['status', 'updated_at'])

        log_audit(
            request=request, user=actor, action='delivery_status', instance=delivery,
            changed_field='status', old_value=old_status, new_value=new_status,
            object_repr=f'Delivery #{delivery.pk} (Order {order.order_number})',
        )
    return delivery
