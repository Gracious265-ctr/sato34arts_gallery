from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from artworks.models import Artwork
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment
from payments.services import cod_summary
from system_audit.models import AuditLog
from staff.decorators import staff_required
from django.shortcuts import render


@staff_required
def dashboard(request):
    now = timezone.now()
    paid = Payment.objects.filter(method='cod', status='paid').exclude(
        order__status__in=['cancelled', 'refunded'])
    outstanding = Payment.objects.filter(method='cod', status__in=['pending', 'initiated']).exclude(
        order__status__in=['cancelled', 'refunded'])

    summary = cod_summary(Payment.objects.filter(method='cod'))
    painting_counts = Artwork.objects.aggregate(
        available=Count('id', filter=Q(availability='available')),
        reserved=Count('id', filter=Q(availability='reserved')),
        sold=Count('id', filter=Q(availability='sold')),
        published=Count('id', filter=Q(publication='published')),
        draft=Count('id', filter=Q(publication='draft')),
    )

    cod_queue = (Order.objects.select_related('payment', 'delivery')
                 .filter(payment__method='cod', payment__status__in=['pending', 'initiated'])
                 .exclude(status__in=['cancelled', 'refunded']).order_by('created_at')[:10])
    expiring = (Order.objects.select_related('delivery')
                .filter(status__in=['pending', 'processing'],
                        reservation_expires_at__isnull=False,
                        reservation_expires_at__lte=now + timedelta(hours=24),
                        reservation_expires_at__gte=now)
                .order_by('reservation_expires_at')[:10])
    delivery_exceptions = (Delivery.objects.select_related('order')
                           .filter(status='exception').order_by('updated_at')[:10])

    context = {
        'confirmed_cod_sales': summary['paid'],
        'outstanding_cod': summary['outstanding'],
        'outstanding_cod_count': outstanding.count(),
        'active_reservations': painting_counts['reserved'],
        'deliveries_in_motion': Delivery.objects.filter(
            status__in=['processing', 'shipped', 'out_for_delivery']).count(),
        'painting_counts': painting_counts,
        'cod_queue': cod_queue,
        'expiring_reservations': expiring,
        'delivery_exceptions': delivery_exceptions,
        'recent_orders': Order.objects.select_related('payment', 'delivery').order_by('-created_at')[:8],
        'recent_audit': AuditLog.objects.select_related('user').order_by('-timestamp')[:8],
        'now': now,
    }
    return render(request, 'staff/dashboard.html', context)
