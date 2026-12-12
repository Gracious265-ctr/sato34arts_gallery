from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from deliveries.services import DeliveryTransitionError, update_delivery_status
from orders.models import Order
from orders.services import OrderActionError, add_order_note, cancel_order
from payments.services import PaymentError, confirm_cod_payment
from staff.decorators import staff_required
from staff.forms import CODConfirmForm, DeliveryStatusForm, OrderCancelForm, OrderNoteForm
from staff.utils import audit_entries_for_order

PAGE_SIZE = 20
ORDER_STATUSES = Order.ORDER_STATUS_CHOICES
PAYMENT_STATUSES = [
    ('pending', 'Pending'), ('initiated', 'Initiated'), ('paid', 'Paid'),
    ('failed', 'Failed'), ('refunded', 'Refunded'), ('cancelled', 'Cancelled'),
]
DELIVERY_STATUSES = [
    ('pending', 'Pending'), ('processing', 'Processing'), ('shipped', 'Shipped'),
    ('out_for_delivery', 'Out for Delivery'), ('delivered', 'Delivered'),
    ('exception', 'Delivery Exception'), ('cancelled', 'Cancelled'),
]


@staff_required
def order_list(request):
    qs = Order.objects.select_related('payment', 'delivery').prefetch_related('items')
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(
            Q(order_number__icontains=q)
            | Q(customer_name__icontains=q)
            | Q(customer_phone__icontains=q)
            | Q(customer_email__icontains=q)
            | Q(items__artwork_title__icontains=q)
            | Q(items__artwork_reference__icontains=q)
        ).distinct()
    order_status = (request.GET.get('order_status') or '').strip()
    if order_status:
        qs = qs.filter(status=order_status)
    payment_status = (request.GET.get('payment_status') or '').strip()
    if payment_status:
        qs = qs.filter(payment__status=payment_status)
    delivery_status = (request.GET.get('delivery_status') or '').strip()
    if delivery_status:
        qs = qs.filter(delivery__status=delivery_status)
    start = (request.GET.get('start') or '').strip()
    end = (request.GET.get('end') or '').strip()
    if start:
        qs = qs.filter(created_at__date__gte=start)
    if end:
        qs = qs.filter(created_at__date__lte=end)
    sort = (request.GET.get('sort') or 'newest').strip()
    qs = qs.order_by({'oldest': 'created_at', 'total_high': '-total_price', 'total_low': 'total_price'}.get(sort, '-created_at'))

    page_obj = Paginator(qs, PAGE_SIZE).get_page(request.GET.get('page'))
    return render(request, 'staff/orders/list.html', {
        'page_obj': page_obj, 'orders': page_obj.object_list,
        'order_statuses': ORDER_STATUSES, 'payment_statuses': PAYMENT_STATUSES,
        'delivery_statuses': DELIVERY_STATUSES, 'sort': sort,
        'filters': {
            'q': q, 'order_status': order_status, 'payment_status': payment_status,
            'delivery_status': delivery_status, 'start': start, 'end': end,
        },
    })


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related('payment', 'delivery')
        .prefetch_related('items__artwork', 'delivery__status_history__changed_by'),
        pk=pk,
    )
    delivery = getattr(order, 'delivery', None)
    payment = getattr(order, 'payment', None)
    entries = audit_entries_for_order(order)
    context = {
        'order': order,
        'payment': payment,
        'delivery': delivery,
        'delivery_history': delivery.status_history.select_related('changed_by').all() if delivery else [],
        'audit_entries': entries[:50],
        'internal_notes': [e for e in entries if e.action == 'order_note'][:50],
        'delivery_form': DeliveryStatusForm(initial={'status': delivery.status}) if delivery else DeliveryStatusForm(),
        'allowed_delivery_statuses': [],
        'cod_form': CODConfirmForm(),
        'cancel_form': OrderCancelForm(),
        'note_form': OrderNoteForm(),
    }
    if delivery:
        from deliveries.services import ALLOWED_TRANSITIONS
        allowed = ALLOWED_TRANSITIONS.get(delivery.status, set())
        context['allowed_delivery_statuses'] = [
            (key, label) for key, label in DELIVERY_STATUSES if key in allowed
        ]
    return render(request, 'staff/orders/detail.html', context)


@staff_required
@require_POST
def order_delivery_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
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
    return redirect('staff:order_detail', pk=pk)


@staff_required
@require_POST
def order_confirm_cod(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = CODConfirmForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter the exact amount received.')
    else:
        try:
            payment, changed = confirm_cod_payment(
                order=order, received_amount=form.cleaned_data['received_amount'],
                actor=request.user, request=request,
            )
            if changed:
                messages.success(request, f'COD payment for {order.order_number} confirmed.')
            else:
                messages.info(request, 'This COD payment was already confirmed.')
        except PaymentError as exc:
            messages.error(request, str(exc))
    return redirect('staff:order_detail', pk=pk)


@staff_required
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = OrderCancelForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'A reason of at least 5 characters is required.')
    else:
        try:
            cancel_order(order=order, reason=form.cleaned_data['reason'],
                          actor=request.user, request=request)
            messages.success(request, 'Order cancelled and reserved paintings released.')
        except OrderActionError as exc:
            messages.error(request, str(exc))
    return redirect('staff:order_detail', pk=pk)


@staff_required
@require_POST
def order_note(request, pk):
    order = get_object_or_404(Order, pk=pk)
    form = OrderNoteForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Write a note before saving.')
    else:
        add_order_note(order=order, note=form.cleaned_data['note'],
                       actor=request.user, request=request)
        messages.success(request, 'Internal note saved.')
    return redirect('staff:order_detail', pk=pk)
