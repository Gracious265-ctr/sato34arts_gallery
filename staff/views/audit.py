from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.urls import reverse
from django.utils.dateparse import parse_date

from artworks.models import Artwork
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment
from staff.decorators import staff_required
from system_audit.models import AuditLog


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _attach_links(logs):
    logs = list(logs)
    order_ids = {_int(log.object_id) for log in logs if log.model_name == 'Order'} - {None}
    artwork_ids = {_int(log.object_id) for log in logs if log.model_name == 'Artwork'} - {None}
    delivery_ids = {_int(log.object_id) for log in logs if log.model_name == 'Delivery'} - {None}
    payment_ids = {_int(log.object_id) for log in logs if log.model_name == 'Payment'} - {None}

    existing_orders = set(Order.objects.filter(pk__in=order_ids).values_list('pk', flat=True))
    existing_artworks = set(Artwork.objects.filter(pk__in=artwork_ids).values_list('pk', flat=True))
    delivery_map = dict(Delivery.objects.filter(pk__in=delivery_ids).values_list('pk', 'order_id'))
    payment_map = dict(Payment.objects.filter(pk__in=payment_ids).values_list('pk', 'order_id'))

    for log in logs:
        oid = _int(log.object_id)
        link = None
        if log.model_name == 'Order' and oid in existing_orders:
            link = reverse('staff:order_detail', args=[oid])
        elif log.model_name == 'Artwork' and oid in existing_artworks:
            link = reverse('staff:painting_edit', args=[oid])
        elif log.model_name == 'Delivery' and oid in delivery_map:
            link = reverse('staff:order_detail', args=[delivery_map[oid]])
        elif log.model_name == 'Payment' and oid in payment_map:
            link = reverse('staff:order_detail', args=[payment_map[oid]])
        log.link_url = link
    return logs


@staff_required
def audit_list(request):
    logs = AuditLog.objects.select_related('user').order_by('-timestamp')

    action = (request.GET.get('action') or '').strip()
    if action:
        logs = logs.filter(action=action)
    model_name = (request.GET.get('model') or '').strip()
    if model_name:
        logs = logs.filter(model_name=model_name)
    user = (request.GET.get('user') or '').strip()
    if user:
        logs = logs.filter(Q(user__email__icontains=user) | Q(object_repr__icontains=user))
    start = parse_date(request.GET.get('start') or '')
    if start:
        logs = logs.filter(timestamp__date__gte=start)
    end = parse_date(request.GET.get('end') or '')
    if end:
        logs = logs.filter(timestamp__date__lte=end)
    q = (request.GET.get('q') or '').strip()
    if q:
        logs = logs.filter(
            Q(object_repr__icontains=q) | Q(object_id__icontains=q)
            | Q(changed_field__icontains=q) | Q(old_value__icontains=q)
            | Q(new_value__icontains=q)
        )

    page_obj = Paginator(logs, 30).get_page(request.GET.get('page'))
    return render(request, 'staff/audit/list.html', {
        'page_obj': page_obj,
        'logs': _attach_links(page_obj.object_list),
        'actions': AuditLog.ACTION_CHOICES,
        'model_names': AuditLog.objects.order_by().values_list('model_name', flat=True).distinct(),
        'filters': {
            'action': action, 'model': model_name, 'user': user,
            'start': request.GET.get('start') or '', 'end': request.GET.get('end') or '', 'q': q,
        },
    })
