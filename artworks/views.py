from django.shortcuts import render, get_object_or_404
from django.db.models import Q, Count, Avg
from django.core.paginator import Paginator

from .models import Artwork, ArtworkImage, Category


def gallery(request):
    """
    Gallery listing page with search, filter, and sorting.
    """
    artworks = Artwork.objects.filter(
        availability='available',
        publication='published'
    ).select_related('category').prefetch_related('images')

    # Search
    query = request.GET.get('q', '').strip()
    if query:
        artworks = artworks.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(reference_code__icontains=query)
        )

    # Filter by category
    category_id = request.GET.get('category', '').strip()
    selected_category = None
    if category_id:
        try:
            selected_category = int(category_id)
            artworks = artworks.filter(category_id=selected_category)
        except (TypeError, ValueError):
            category_id = ''
            selected_category = None

    # Filter by price range
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    if min_price:
        try:
            artworks = artworks.filter(price__gte=float(min_price))
        except ValueError:
            min_price = ''
    if max_price:
        try:
            artworks = artworks.filter(price__lte=float(max_price))
        except ValueError:
            max_price = ''

    # Sorting
    sort_by = request.GET.get('sort', 'newest')
    if sort_by == 'price_low':
        artworks = artworks.order_by('price')
    elif sort_by == 'price_high':
        artworks = artworks.order_by('-price')
    elif sort_by == 'popularity':
        # Fall back to newest until a Review model exists, so it does not crash.
        artworks = artworks.order_by('-created_at')
    else:  # newest
        sort_by = 'newest'
        artworks = artworks.order_by('-created_at')

    # Pagination
    paginator = Paginator(artworks, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Get categories for filter
    categories = Category.objects.filter(is_active=True)

    # Preserve filters in pagination links
    params = request.GET.copy()
    params.pop('page', None)
    querystring = params.urlencode()

    context = {
        'page_obj': page_obj,
        'categories': categories,
        'search_query': query,
        'q': query,
        'selected_category': selected_category,
        'sort_by': sort_by,
        'min_price': min_price,
        'max_price': max_price,
        'querystring': querystring,
    }
    return render(request, 'artworks/gallery.html', context)


def artwork_detail(request, reference_code):
    """
    Artwork detail page.
    Shows published paintings of any availability status.
    Draft and archived paintings 404.
    """
    artwork = get_object_or_404(
        Artwork.objects.select_related('category')
            .prefetch_related('images'),
        reference_code=reference_code,
        publication='published'
    )

    # Build gallery image list (cover first), avoid duplicates.
    gallery_images = []
    seen = set()

    def _add(image_obj, display_obj, thumb_obj, alt):
        url = image_obj.url if image_obj else None
        if not url or url in seen:
            return
        seen.add(url)
        gallery_images.append({
            'url': url,
            'display_url': (display_obj.url if display_obj else url),
            'thumb_url': (thumb_obj.url if thumb_obj else url),
            'alt': alt,
        })

    if artwork.primary_photo:
        _add(artwork.primary_photo, artwork.primary_photo_display or artwork.primary_photo, artwork.primary_photo_card or artwork.primary_photo, artwork.title)

    for img in artwork.images.all():
        if img.image:
            caption = (img.caption or '').strip()
            alt = f"{artwork.title} - {caption}" if caption else artwork.title
            _add(img.image, img.image_display or img.image, img.image_card or img.image, alt)

    # Get related artworks in same category (published only, any availability)
    related = Artwork.objects.filter(
        category=artwork.category,
        publication='published'
    ).exclude(pk=artwork.pk).select_related('category').prefetch_related('images')[:4]

    context = {
        'artwork': artwork,
        'gallery_images': gallery_images,
        'related_artworks': related,
    }
    return render(request, 'artworks/artwork_detail.html', context)


def about(request):
    """
    About page - presents business as Sat34Arts Gallery only.
    """
    return render(request, 'artworks/about.html')


def contact(request):
    """
    Contact page.
    """
    return render(request, 'artworks/contact.html')
