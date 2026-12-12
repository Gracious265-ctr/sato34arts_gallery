from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from deliveries.models import Delivery, DeliveryStatusHistory
from system_audit.utils import log_audit


def cod_ledger(*, start=None, end=None, status='', query=''):
    """Shared COD ledger queryset for the Payments page and Reports."""
    from .models import Payment

    qs = Payment.objects.filter(method='cod').select_related('order')
    if start:
        qs = qs.filter(created_at__date__gte=start)
    if end:
        qs = qs.filter(created_at__date__lte=end)
    if status:
        qs = qs.filter(status=status)
    if query:
        qs = qs.filter(
            Q(order__order_number__icontains=query)
            | Q(order__customer_name__icontains=query)
            | Q(order__customer_phone__icontains=query)
            | Q(order__customer_email__icontains=query)
            | Q(transaction_reference__icontains=query)
        )
    return qs


def cod_summary(qs=None):
    """Totals for a COD ledger queryset. Amounts are Decimal, never None."""
    from .models import Payment

    qs = qs if qs is not None else Payment.objects.filter(method='cod')
    totals = qs.aggregate(
        paid=Sum('amount', filter=Q(status='paid')),
        outstanding=Sum('amount', filter=Q(status__in=['pending', 'initiated'])),
        cancelled=Sum('amount', filter=Q(status='cancelled')),
        failed=Sum('amount', filter=Q(status='failed')),
        refunded=Sum('amount', filter=Q(status='refunded')),
        fees=Sum('fee_amount', filter=Q(status='paid')),
        refunds=Sum('refund_amount', filter=Q(status='paid')),
    )
    zero = Decimal('0.00')
    paid = totals.get('paid') or zero
    fees = totals.get('fees') or zero
    refunds = totals.get('refunds') or zero
    return {
        'paid': paid,
        'outstanding': totals.get('outstanding') or zero,
        'cancelled': totals.get('cancelled') or zero,
        'failed': totals.get('failed') or zero,
        'refunded': totals.get('refunded') or zero,
        'fees': fees,
        'refunds': refunds,
        'net': paid - fees - refunds,
    }



class PaymentError(Exception):
    pass


def confirm_cod_payment(*, order, received_amount, actor=None, request=None):
    """Confirm an exact COD cash amount.

    Idempotent: a second confirmation returns (payment, False) without
    creating another attempt or audit entry.
    """
    from orders.models import Order
    from .models import Payment, PaymentAttempt

    if not isinstance(received_amount, Decimal):
        received_amount = Decimal(str(received_amount))

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        payment, _ = Payment.objects.select_for_update().get_or_create(
            order=order,
            defaults={
                'method': order.payment_method,
                'status': 'pending',
                'amount': order.total_with_delivery,
                'currency': getattr(settings, 'PAYMENT_CURRENCY', 'MWK'),
            },
        )
        if payment.amount != order.total_with_delivery:
            payment.amount = order.total_with_delivery
            payment.save(update_fields=['amount', 'updated_at'])
        if payment.method != 'cod':
            raise PaymentError('Only Cash on Delivery payments can be confirmed here.')
        if payment.status == 'paid':
            return payment, False
        if order.status in ('cancelled', 'refunded'):
            raise PaymentError('Cannot confirm payment for a cancelled or refunded order.')
        if received_amount != order.total_with_delivery:
            raise PaymentError(
                f'Exact amount required. Expected MWK {order.total_with_delivery}, '
                f'received MWK {received_amount}.'
            )

        old_payment_status = payment.status
        payment.status = 'paid'
        payment.paid_at = timezone.now()
        payment.transaction_reference = payment.transaction_reference or f'COD-{order.order_number or order.pk}'
        payment.save()

        PaymentAttempt.objects.create(
            payment=payment,
            status='succeeded',
            gateway='cod',
            response_message=f'Cash collected on delivery (manual confirmation). Amount: {received_amount}.',
        )

        delivery, _ = Delivery.objects.select_for_update().get_or_create(
            order=order, defaults={'delivery_address': ''},
        )
        old_delivery_status = delivery.status
        if delivery.status != 'delivered':
            delivery.status = 'delivered'
            if not delivery.delivered_at:
                delivery.delivered_at = timezone.now()
            delivery.save(update_fields=['status', 'delivered_at', 'updated_at'])
            DeliveryStatusHistory.objects.create(
                delivery=delivery, previous_status=old_delivery_status, new_status='delivered',
                changed_by=actor, notes='Auto-updated after COD payment confirmation.',
            )

        order.status = 'delivered'
        order.save(update_fields=['status', 'updated_at'])

        for item in order.items.select_related('artwork').select_for_update().all():
            art = item.artwork
            if art.availability != 'sold':
                art.availability = 'sold'
                art.publication = 'archived'
                art.save(update_fields=['availability', 'publication', 'updated_at'])

        log_audit(
            request=request, user=actor, action='payment_status', instance=payment,
            changed_field='status', old_value=old_payment_status, new_value='paid',
            object_repr=f'Payment #{payment.pk} (Order {order.order_number})',
        )
    return payment, True
