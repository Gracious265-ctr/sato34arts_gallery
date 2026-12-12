def cart_count(request):
    """
    Context processor to provide cart item count.
    Import is done inside the function to avoid RuntimeError
    when Django models are not fully loaded during template rendering.
    """
    from .models import Cart
    
    cart_id = request.session.get('cart_id')
    if cart_id:
        try:
            cart = Cart.objects.get(id=cart_id)
            return {'cart_count': cart.total_items}
        except Cart.DoesNotExist:
            pass
    return {'cart_count': 0}