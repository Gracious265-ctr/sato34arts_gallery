from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from .models import Wishlist, WishlistItem
from artworks.models import Artwork


@login_required
def wishlist_view(request):
    """
    Display the user's wishlist.
    """
    wishlist, created = Wishlist.objects.get_or_create(user=request.user)
    items = wishlist.items.all()
    
    context = {
        'wishlist': wishlist,
        'items': items,
        'total_items': items.count(),
    }
    return render(request, 'wishlist/wishlist.html', context)


@login_required
@require_POST
def toggle_wishlist(request, artwork_id):
    """
    Toggle an artwork in the user's wishlist (save/remove).
    """
    artwork = get_object_or_404(Artwork, pk=artwork_id, publication='published')
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    item = WishlistItem.objects.filter(wishlist=wishlist, artwork=artwork).first()
    if item:
        item.delete()
        messages.success(request, f'"{artwork.title}" was removed from your wishlist.')
    else:
        if artwork.availability != 'available':
            messages.error(request, 'Only available artworks can be added to your wishlist.')
        else:
            WishlistItem.objects.create(wishlist=wishlist, artwork=artwork)
            messages.success(request, f'"{artwork.title}" was saved to your wishlist.')

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER')
    if next_url:
        return redirect(next_url)
    return redirect('artworks:detail', reference_code=artwork.reference_code)


@login_required
@require_POST
def add_to_wishlist(request, artwork_id):
    """
    Add an artwork to the user's wishlist. POST only.
    """
    artwork = get_object_or_404(Artwork, pk=artwork_id, availability='available', publication='published')
    wishlist, created = Wishlist.objects.get_or_create(user=request.user)

    item, created = WishlistItem.objects.get_or_create(
        wishlist=wishlist,
        artwork=artwork
    )

    if created:
        messages.success(request, f'"{artwork.title}" was saved to your wishlist.')
    else:
        messages.info(request, f'"{artwork.title}" is already in your wishlist.')

    return redirect('wishlist:wishlist_view')


@login_required
@require_POST
def remove_from_wishlist(request, item_id):
    """
    Remove an item from the user's wishlist. POST only.
    """
    item = get_object_or_404(WishlistItem, pk=item_id, wishlist__user=request.user)
    artwork_title = item.artwork.title
    item.delete()
    messages.success(request, f'"{artwork_title}" was removed from your wishlist.')
    return redirect('wishlist:wishlist_view')