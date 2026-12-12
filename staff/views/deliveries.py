from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from deliveries.models import Delivery
from deliveries.services import ALLOWED_TRANSITIONS, DeliveryTransitionError, update_delivery_status
from orders.models import Order
from staff.decorators import staff_required
from staff.forms import DeliveryStatusForm


@staff_required
def delivery_list(request):
    status_filter = (request.GET.get('status') or '').strip()
    qs = Delivery.objects.select_related('order').order_by('status', 'created_at')
    if status_filter:
        qs = qs.filter(status=status_filter)
    counts = {row['status']: row['n'] for row in Delivery.objects.values('status').annotate(n=Count('id'))}
    page_obj = Paginator(qs, 20).get_page(request.GET.get('page'))
    deliveries = list(page_obj.object_list)
    for delivery in deliveries:
        delivery.allowed_statuses = [
            (key, label) for key, label in Delivery.STATUS_CHOICES
            if key in ALLOWED_TRANSITIONS.get(delivery.status, set())
        ]
    return render(request, 'staff/deliveries/list.html', {
        'page_obj': page_obj,
        'deliveries': deliveries,
        'status_filter': status_filter,
        'status_choices': Delivery.STATUS_CHOICES,
        'status_tabs': [
            {'value': key, 'label': label, 'count': counts.get(key, 0)}
            for key, label in Delivery.STATUS_CHOICES
        ],
        'counts': counts,
        'total_count': Delivery.objects.count(),
    })


@staff_required
@require_POST
def delivery_status(request, order_pk):
    order = get_object_or_404(Order, pk=order_pk)
    form = DeliveryStatusForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Choose a delivery status.')
    else:
        try:
            update_delivery_status(
                order=order, new_status=form.cleaned_data['status'],
                note=form.cleaned_data.get('note', ''), actor=request.user, request=request,
            )
            messages.success(request, 'Delivery status updated.')
        except DeliveryTransitionError as exc:
            messages.error(request, str(exc))
    next_url = request.POST.get('next') or ''
    if next_url.startswith('/studio/'):
        return redirect(next_url)
    return redirect('staff:delivery_list')
