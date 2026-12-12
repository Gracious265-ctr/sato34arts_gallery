from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from artworks.models import Category
from system_audit.utils import log_audit
from staff.decorators import staff_required
from staff.forms import CategoryForm


@staff_required
def category_list(request):
    categories = Category.objects.annotate(painting_count=Count('artworks')).order_by('name')
    return render(request, 'staff/categories/list.html', {
        'categories': categories,
        'form': CategoryForm(),
    })


@staff_required
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save()
            log_audit(request=request, user=request.user, action='category_changed',
                      instance=category, changed_field='created', new_value=category.name,
                      object_repr=f'Category {category.name}')
            messages.success(request, 'Category created.')
            return redirect('staff:category_list')
    else:
        form = CategoryForm()
    return render(request, 'staff/categories/form.html', {'form': form, 'category': None})


@staff_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    old_name = category.name
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            with transaction.atomic():
                category = form.save()
                log_audit(request=request, user=request.user, action='category_changed',
                          instance=category, changed_field='name', old_value=old_name,
                          new_value=category.name, object_repr=f'Category {category.name}')
            messages.success(request, 'Category updated.')
            return redirect('staff:category_list')
    else:
        form = CategoryForm(instance=category)
    return render(request, 'staff/categories/form.html', {'form': form, 'category': category})


@staff_required
@require_POST
def category_toggle(request, pk):
    with transaction.atomic():
        category = get_object_or_404(Category.objects.select_for_update(), pk=pk)
        category.is_active = not category.is_active
        category.save(update_fields=['is_active', 'updated_at'])
        log_audit(request=request, user=request.user, action='category_changed',
                  instance=category, changed_field='is_active',
                  old_value=str(not category.is_active), new_value=str(category.is_active),
                  object_repr=f'Category {category.name}')
    messages.success(request, 'Category status updated.')
    return redirect('staff:category_list')


@staff_required
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if category.artworks.exists():
        messages.error(request, 'This category is in use by paintings and cannot be deleted. Deactivate it instead.')
        return redirect('staff:category_list')
    with transaction.atomic():
        category = Category.objects.select_for_update().get(pk=pk)
        if category.artworks.exists():
            messages.error(request, 'This category is in use by paintings and cannot be deleted.')
            return redirect('staff:category_list')
        log_audit(request=request, user=request.user, action='category_changed',
                  instance=category, changed_field='deleted', old_value=category.name,
                  object_repr=f'Category {category.name}')
        category.delete()
    messages.success(request, 'Category deleted.')
    return redirect('staff:category_list')
