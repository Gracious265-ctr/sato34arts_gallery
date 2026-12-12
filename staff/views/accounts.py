from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import CustomUser
from system_audit.utils import log_audit
from staff.decorators import superuser_required
from staff.forms import StaffCreateForm, StaffSetPasswordForm


def _staff_users():
    return CustomUser.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).order_by('-is_superuser', 'email')


def _render_list(request, create_form=None):
    return render(request, 'staff/accounts/list.html', {
        'staff_users': _staff_users(),
        'create_form': create_form or StaffCreateForm(),
        'active_superusers': CustomUser.objects.filter(is_superuser=True, is_active=True).count(),
    })


@superuser_required
def staff_list(request):
    return _render_list(request)


@superuser_required
@require_POST
def staff_create(request):
    form = StaffCreateForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please correct the errors below.')
        return _render_list(request, create_form=form)
    email = form.cleaned_data['email']
    username = email
    counter = 1
    while CustomUser.objects.filter(username=username).exists():
        counter += 1
        username = f'{email}-{counter}'
    user = CustomUser(
        email=email, username=username,
        first_name=form.cleaned_data.get('first_name', ''),
        last_name=form.cleaned_data.get('last_name', ''),
        is_staff=True, is_administrator=True, is_active=True,
    )
    user.set_password(form.cleaned_data['password1'])
    user.save()
    log_audit(request=request, user=request.user, action='staff_account_changed',
              instance=user, changed_field='created', new_value=user.email,
              object_repr=f'Staff account created: {user.email}')
    messages.success(request, f'Staff account {user.email} created.')
    return redirect('staff:staff_list')


@superuser_required
@require_POST
def staff_toggle(request, pk):
    target = get_object_or_404(CustomUser, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, 'You cannot deactivate your own account.')
        return redirect('staff:staff_list')
    if target.is_active and target.is_superuser:
        active_supers = CustomUser.objects.filter(is_superuser=True, is_active=True).count()
        if active_supers <= 1:
            messages.error(request, 'You cannot deactivate the last active superuser.')
            return redirect('staff:staff_list')
    old = target.is_active
    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    log_audit(request=request, user=request.user, action='staff_account_changed',
              instance=target, changed_field='is_active', old_value=str(old),
              new_value=str(target.is_active), object_repr=f'Staff account {target.email}')
    messages.success(request, f'{target.email} is now {"active" if target.is_active else "inactive"}.')
    return redirect('staff:staff_list')


@superuser_required
def staff_password(request, pk):
    target = get_object_or_404(CustomUser, pk=pk)
    form = StaffSetPasswordForm(request.POST or None, target_user=target)
    if request.method == 'POST' and form.is_valid():
        target.set_password(form.cleaned_data['password1'])
        target.save(update_fields=['password'])
        log_audit(request=request, user=request.user, action='staff_account_changed',
                  instance=target, changed_field='password', new_value='changed',
                  object_repr=f'Password reset for {target.email}')
        messages.success(request, f'Password updated for {target.email}.')
        return redirect('staff:staff_list')
    return render(request, 'staff/accounts/password.html', {'form': form, 'target': target})
