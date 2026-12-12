from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.views.decorators.http import require_POST

from .models import Cart, CartItem
from artworks.models import Artwork
from orders.forms import CheckoutForm


def _get_request_cart(request):
    cart_id = request.session.get('cart_id')
    if not cart_id:
        return None
    cart = Cart.objects.filter(id=cart_id).first()
    if not cart:
        request.session.pop('cart_id', None)
        return None
    return cart


def cart_detail(request):
    """
    Display the shopping cart details.
    """
    cart = _get_request_cart(request)
    if cart:
        cart_items = cart.items.select_related('artwork', 'artwork__category').prefetch_related('artwork__images').all()
        total_price = cart.total_price
        total_items = cart.total_items
    else:
        cart_items = []
        total_price = 0
        total_items = 0

    context = {
        'cart_items': cart_items,
        'total_price': total_price,
        'total_items': total_items,
    }
    return render(request, 'cart/cart_detail.html', context)


@require_POST
def add_to_cart(request, artwork_id):
    """
    Add an artwork to the shopping cart. POST only (unique original: qty 1).
    """
    artwork = get_object_or_404(Artwork, pk=artwork_id, availability='available', publication='published')

    cart = _get_request_cart(request)
    if not cart:
        cart = Cart.objects.create()
        request.session['cart_id'] = cart.id

    requested_qty = str(request.POST.get('quantity', '1')).strip()
    if requested_qty not in ('', '1'):
        messages.error(request, 'Original artworks are one-of-one. Quantity is fixed at 1.')
        return redirect('artworks:detail', reference_code=artwork.reference_code)

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        artwork=artwork,
        defaults={'quantity': 1}
    )

    if not created:
        if cart_item.quantity != 1:
            cart_item.quantity = 1
            cart_item.save(update_fields=['quantity'])
        messages.info(request, f'"{artwork.title}" is already in your cart.')
    else:
        messages.success(request, f'"{artwork.title}" was added to your cart.')

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('cart:cart_detail')


@require_POST
def remove_from_cart(request, item_id):
    """
    Remove an item from the shopping cart. POST only.
    """
    cart = _get_request_cart(request)
    if not cart:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    cart_item = CartItem.objects.filter(id=item_id, cart=cart).select_related('artwork').first()
    if not cart_item:
        messages.error(request, 'That cart item could not be found.')
        return redirect('cart:cart_detail')

    title = cart_item.artwork.title
    cart_item.delete()
    messages.success(request, f'"{title}" was removed from your cart.')

    if not cart.items.exists():
        cart.delete()
        request.session.pop('cart_id', None)

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('cart:cart_detail')


def checkout(request):
    """
    Checkout view for placing orders (guest or logged-in).
    """
    cart_id = request.session.get('cart_id')
    if not cart_id:
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    try:
        cart = Cart.objects.get(id=cart_id)
        cart_items = cart.items.select_related('artwork', 'artwork__category').prefetch_related('artwork__images').all()
        total_price = cart.total_price
        total_items = cart.total_items

        if total_items == 0:
            messages.error(request, 'Your cart is empty.')
            return redirect('cart:cart_detail')
    except Cart.DoesNotExist:
        request.session.pop('cart_id', None)
        messages.error(request, 'Your cart is empty.')
        return redirect('cart:cart_detail')

    form = CheckoutForm(initial={'payment_method': 'cod'})

    context = {
        'cart_items': cart_items,
        'total_price': total_price,
        'total_items': total_items,
        'form': form,
    }
    return render(request, 'cart/checkout.html', context)
