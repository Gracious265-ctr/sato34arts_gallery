from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from artworks.models import Artwork, Category
from artworks.services import ArtworkActionError, archive_painting, publish_painting, unpublish_painting
from system_audit.utils import log_audit
from staff.decorators import staff_required
from staff.forms import PaintingForm
from staff.forms.paintings import ArtworkImageFormSet

PAGE_SIZE = 20


def _painting_queryset(request):
    qs = Artwork.objects.select_related('category').prefetch_related('images')
    q = (request.GET.get('q') or '').strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(reference_code__icontains=q))
    publication = (request.GET.get('publication') or '').strip()
    if publication in dict(Artwork.PUBLICATION_CHOICES):
        qs = qs.filter(publication=publication)
    availability = (request.GET.get('availability') or '').strip()
    if availability in dict(Artwork.AVAILABILITY_CHOICES):
        qs = qs.filter(availability=availability)
    category = (request.GET.get('category') or '').strip()
    if category.isdigit():
        qs = qs.filter(category_id=category)
    sort = (request.GET.get('sort') or 'newest').strip()
    ordering = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'price_low': 'price',
        'price_high': '-price',
        'title': 'title',
    }.get(sort, '-created_at')
    return qs.order_by(ordering), {
        'q': q, 'publication': publication, 'availability': availability,
        'category': category, 'sort': sort,
    }


@staff_required
def painting_list(request):
    qs, filters = _painting_queryset(request)
    page_obj = Paginator(qs, PAGE_SIZE).get_page(request.GET.get('page'))
    context = {
        'page_obj': page_obj,
        'paintings': page_obj.object_list,
        'categories': Category.objects.all().order_by('name'),
        'publication_choices': Artwork.PUBLICATION_CHOICES,
        'availability_choices': Artwork.AVAILABILITY_CHOICES,
        'counts': Artwork.objects.aggregate(
            total=Count('id'),
            available=Count('id', filter=Q(availability='available')),
            reserved=Count('id', filter=Q(availability='reserved')),
            sold=Count('id', filter=Q(availability='sold')),
            published=Count('id', filter=Q(publication='published')),
            draft=Count('id', filter=Q(publication='draft')),
            archived=Count('id', filter=Q(publication='archived')),
        ),
        'filters': filters,
    }
    return render(request, 'staff/paintings/list.html', context)


@staff_required
def painting_create(request):
    if request.method == 'POST':
        form = PaintingForm(request.POST, request.FILES)
        formset = ArtworkImageFormSet(request.POST, request.FILES, instance=Artwork())
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                art = form.save()
                formset.instance = art
                formset.save()
                log_audit(request=request, user=request.user, action='painting_created',
                          instance=art, changed_field='', new_value=art.reference_code,
                          object_repr=f'Painting {art.reference_code} - {art.title}')
            messages.success(request, f'Painting {art.reference_code} created.')
            return redirect('staff:painting_edit', pk=art.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PaintingForm()
        formset = ArtworkImageFormSet(instance=Artwork())
    return render(request, 'staff/paintings/form.html', {
        'form': form, 'formset': formset, 'painting': None,
    })


@staff_required
def painting_edit(request, pk):
    painting = get_object_or_404(Artwork, pk=pk)
    if request.method == 'POST':
        with transaction.atomic():
            painting = Artwork.objects.select_for_update().get(pk=pk)
            form = PaintingForm(request.POST, request.FILES, instance=painting)
            formset = ArtworkImageFormSet(request.POST, request.FILES, instance=painting)
            if form.is_valid() and formset.is_valid():
                art = form.save()
                formset.instance = art
                formset.save()
                log_audit(request=request, user=request.user, action='painting_updated',
                          instance=art, changed_field='', new_value='updated',
                          object_repr=f'Painting {art.reference_code} - {art.title}')
                messages.success(request, 'Painting updated.')
                return redirect('staff:painting_edit', pk=painting.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = PaintingForm(instance=painting)
        formset = ArtworkImageFormSet(instance=painting)
    return render(request, 'staff/paintings/form.html', {
        'form': form, 'formset': formset, 'painting': painting,
    })


@staff_required
@require_POST
def painting_action(request, pk, action):
    painting = get_object_or_404(Artwork, pk=pk)
    try:
        if action == 'publish':
            publish_painting(artwork=painting, actor=request.user, request=request)
            messages.success(request, 'Painting published.')
        elif action == 'unpublish':
            unpublish_painting(artwork=painting, actor=request.user, request=request)
            messages.success(request, 'Painting moved to draft.')
        elif action == 'archive':
            archive_painting(artwork=painting, actor=request.user, request=request)
            messages.success(request, 'Painting archived.')
        else:
            messages.error(request, 'Unknown action.')
    except ArtworkActionError as exc:
        messages.error(request, str(exc))
    return redirect('staff:painting_edit', pk=painting.pk)


@staff_required
@require_POST
def painting_delete(request, pk):
    painting = get_object_or_404(Artwork, pk=pk)
    if painting.order_items.exists():
        messages.error(request, 'This painting has order history and cannot be deleted. Archive it instead.')
        return redirect('staff:painting_edit', pk=painting.pk)
    with transaction.atomic():
        painting = Artwork.objects.select_for_update().get(pk=pk)
        if painting.order_items.exists():
            messages.error(request, 'This painting has order history and cannot be deleted. Archive it instead.')
            return redirect('staff:painting_edit', pk=painting.pk)
        log_audit(request=request, user=request.user, action='painting_deleted',
                  instance=painting, changed_field='', old_value=painting.reference_code,
                  object_repr=f'Painting {painting.reference_code} - {painting.title}')
        painting.delete()
    messages.success(request, 'Painting deleted.')
    return redirect('staff:painting_list')
