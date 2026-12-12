import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from .forms import CheckoutForm, OrderTrackForm
from .models import Order, OrderItem
from .utils import get_order_for_request_or_404, is_rate_limited, is_admin_user, calculate_delivery_charge, track_order_log
from cart.models import Cart
from artworks.models import Artwork
from deliveries.models import Delivery
from payments.models import Payment

logger = logging.getLogger(__name__)


def checkout(request):
    """Checkout view for placing guest orders (no account required)."""
    cart_id = request.session.get('cart_id')
    if not cart_id:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    cart = Cart.objects.filter(id=cart_id).prefetch_related('items__artwork', 'items__artwork__images').first()
    if not cart or cart.items.count() == 0:
        request.session.pop('cart_id', None)
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    cart_items = list(cart.items.select_related('artwork', 'artwork__category').all())
    total_price = cart.total_price
    total_items = cart.total_items

    form = CheckoutForm(initial={'payment_method': 'cod'})

    context = {
        'cart_items': cart_items,
        'total_price': total_price,
        'total_items': total_items,
        'form': form,
    }
    return render(request, 'cart/checkout.html', context)


@require_POST
def order_place(request):
    """Place a guest order from the shopping cart (Cash on Delivery)."""
    if is_rate_limited(request, 'order_place', limit=10, window_seconds=600):
        messages.error(request, 'Too many checkout attempts. Please wait a few minutes and try again.')
        return redirect('cart:checkout')

    cart_id = request.session.get('cart_id')
    if not cart_id:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    cart = Cart.objects.filter(id=cart_id).prefetch_related('items__artwork').first()
    if not cart:
        request.session.pop('cart_id', None)
        messages.error(request, 'Your cart could not be found.')
        return redirect('cart:cart_detail')

    cart_items = list(cart.items.select_related('artwork').all())
    if not cart_items:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    form = CheckoutForm(request.POST)
    if not form.is_valid():
        # Re-render checkout with errors
        context = {
            'cart_items': cart_items,
            'total_price': cart.total_price,
            'total_items': cart.total_items,
            'form': form,
        }
        return render(request, 'cart/checkout.html', context)

    data = form.cleaned_data
    delivery_address = data['delivery_address']

    try:
        with transaction.atomic():
            # Lock artwork rows and re-check availability inside the transaction.
            artwork_ids = [item.artwork_id for item in cart_items]
            locked = list(
                Artwork.objects.select_for_update().filter(pk__in=artwork_ids).order_by('pk')
            )
            locked_map = {a.pk: a for a in locked}

            unavailable = []
            for item in cart_items:
                art = locked_map.get(item.artwork_id)
                if art is None or art.availability != 'available' or art.publication != 'published':
                    unavailable.append(getattr(art, 'title', f'Artwork #{item.artwork_id}'))

            if unavailable:
                names = ', '.join(unavailable[:3])
                suffix = ' and others' if len(unavailable) > 3 else ''
                messages.error(request, f'Sorry, these artworks are no longer available: {names}{suffix}. Please review your cart.')
                for item in cart_items:
                    art = locked_map.get(item.artwork_id)
                    if art is None or art.availability != 'available' or art.publication != 'published':
                        item.__class__.objects.filter(pk=item.pk).delete()
                return redirect('cart:cart_detail')

            # Server-side pricing from locked DB records only.
            total_price = sum((locked_map[item.artwork_id].price for item in cart_items), Decimal('0.00'))
            delivery_charge = calculate_delivery_charge(delivery_address=delivery_address, subtotal=total_price)

            order = Order.objects.create(
                user=None,
                customer_name=data['customer_name'].strip(),
                customer_email=data['customer_email'].strip().lower(),
                customer_phone=data['customer_phone'],
                total_price=total_price,
                delivery_charge=delivery_charge,
                payment_method='cod',
                status='pending',
            )

            Delivery.objects.create(
                order=order,
                delivery_address=delivery_address,
                status='pending'
            )

            Payment.objects.create(
                order=order,
                method='cod',
                status='pending',
                amount=order.total_with_delivery,
                currency=getattr(settings, 'PAYMENT_CURRENCY', 'MWK'),
                gateway='cod',
            )

            for item in cart_items:
                art = locked_map[item.artwork_id]
                if item.quantity != 1:
                    raise ValueError('Invalid cart quantity.')
                OrderItem.objects.create(
                    order=order,
                    artwork=art,
                    artwork_title=art.title,
                    artwork_reference=art.reference_code,
                    quantity=1,
                    price_snapshot=art.price,
                )
                # Reserve (never sold) until COD is confirmed by admin.
                art.availability = 'reserved'
                art.save(update_fields=['availability', 'updated_at'])

        # Clear the cart
        cart.delete()

        request.session.pop('cart_id', None)
    except Exception:
        logger.exception('Checkout failed for cart_id=%s', cart_id)
        messages.error(request, 'We could not place your order right now. No payment was taken. Please try again.')
        return redirect('cart:checkout')

    # Store token in session as a convenience for this browser (not authorization by itself for others)
    request.session['last_order_token'] = order.access_token
    from system_audit.utils import log_audit
    log_audit(request=request, user=None, action='order_status', instance=order,
              changed_field='status', old_value='', new_value=order.status,
              object_repr=f'Order {order.order_number} (created, COD)')
    request.session['last_order_number'] = order.order_number

    messages.success(request, f'Order {order.order_number} placed successfully! Cash on delivery.')
    return redirect('orders:order_track_detail', order_number=order.order_number, token=order.access_token)


def order_track_detail(request, order_number, token):
    """Guest-safe order tracking detail via tokenized link."""
    if is_rate_limited(request, 'order_track', limit=30, window_seconds=600):
        messages.error(request, 'Too many requests. Please wait a bit and try again.')
        return redirect('orders:order_track')
    order = get_order_for_request_or_404(request, order_number=order_number, token=token)
    context = {
        'order': order,
        'items': order.items.select_related('artwork').all(),
        'is_guest_access': not is_admin_user(request.user),
        'track_token': token,
    }
    return render(request, 'orders/order_track_detail.html', context)


def order_detail(request, order_pk):
    """Display order details. Staff can view any order; a valid guest token grants access."""
    order = get_order_for_request_or_404(request, order_pk=order_pk, token=request.GET.get('token'))
    order_items = order.items.select_related('artwork').all()
    is_admin = is_admin_user(request.user)
    context = {
        'order': order,
        'order_items': order_items,
        'track_token': request.GET.get('token', ''),
        'is_guest_access': not is_admin,
        'is_admin_view': is_admin,
    }
    return render(request, 'orders/order_detail.html', context)


def _legacy_staff_redirect(request, target):
    """301 to the studio equivalent for admins; 404 for everyone else."""
    from django.http import Http404
    from django.urls import reverse
    if not is_admin_user(request.user):
        raise Http404
    return redirect(reverse(target), permanent=True)


def legacy_order_list(request):
    return _legacy_staff_redirect(request, 'staff:order_list')


def legacy_dashboard(request):
    return _legacy_staff_redirect(request, 'staff:dashboard')


def legacy_financial_report(request):
    return _legacy_staff_redirect(request, 'staff:reports')


def order_track_lookup(request):
    """Public order tracking lookup by phone number or email address.
    Customers can enter either their phone number or the email address
    they used at checkout. No login, registration, or order number required.
    Rate-limited and privacy-protected. Results rendered inline, no redirect.
    """
    from django.http import HttpResponse
    generic_error = 'We could not find an order matching those details.'
    form = OrderTrackForm(request.POST or None)
    results = []
    if request.method == 'POST':
        if is_rate_limited(request, 'order_lookup', limit=10, window_seconds=600):
            track_order_log('orders.tracking', '', '', 'lookup_rate_limited')
            return HttpResponse('Too many attempts. Please try again in a few minutes.', status=429)
        elif form.is_valid():
            kind, contact = form.cleaned_data['contact']
            # Look up orders by contact information only (no order number required)
            # Use exact equality on the indexed normalized phone column, or email iexact
            if kind == 'phone':
                orders = Order.objects.filter(customer_phone_normalized=contact)
            elif kind == 'email':
                orders = Order.objects.filter(customer_email__iexact=contact.strip())
            else:
                orders = Order.objects.none()

            # Prefetch related data for efficient rendering
            orders = orders.select_related('payment', 'delivery').prefetch_related('items', 'delivery__status_history')

            # Sort by created_at newest first, cap at 20
            matched_orders = list(orders.order_by('-created_at')[:20])

            for order in matched_orders:
                # Build result data - privacy-safe only, with safe fallbacks
                # Artwork titles
                artwork_titles = []
                try:
                    artwork_titles = [item.artwork_title for item in order.items.select_related('artwork')[:5]]
                except Exception:
                    pass
                # Order date
                order_date = order.created_at
                # Order status
                order_status = dict(Order.ORDER_STATUS_CHOICES).get(order.status, order.status) if order.status else ''
                # Payment status - COD is always pending until confirmed
                payment_status = 'Cash on Delivery'
                try:
                    if order.payment and order.payment.status == 'paid':
                        payment_status = 'Paid'
                except Exception:
                    pass
                # Delivery status
                delivery_status = ''
                delivery_timeline = []
                try:
                    delivery = getattr(order, 'delivery', None)
                    if delivery:
                        delivery_status = dict(Delivery.STATUS_CHOICES).get(delivery.status, delivery.status) if delivery.status else ''
                        try:
                            for entry in delivery.status_history.select_related('changed_by')[:10]:
                                te = dict(Delivery.STATUS_CHOICES).get(entry.new_status, entry.new_status) if entry.new_status else ''
                                delivery_timeline.append({'date': entry.changed_at, 'status': te})
                        except Exception:
                            pass
                except Exception:
                    pass

                result = {
                    'order_number': order.order_number,
                    'order_date': str(order_date) if order_date else '',
                    'artwork_titles': artwork_titles,
                    'order_status': order_status,
                    'payment_status': payment_status,
                    'delivery_status': delivery_status,
                    'delivery_timeline': delivery_timeline,
                }
                results.append(result)

    if request.method == 'POST' and form.is_valid() and not results:
        form.add_error(None, generic_error)

    context = {
        'form': form,
        'results': results,
        'generic_error': generic_error,
    }
    return render(request, 'orders/order_track_lookup.html', context)
