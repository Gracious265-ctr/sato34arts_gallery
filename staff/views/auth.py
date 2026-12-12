import logging

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_http_methods

from orders.utils import get_client_ip, is_admin_user
from staff.decorators import staff_required
from staff.forms import StaffLoginForm, StaffPasswordChangeForm
from staff.utils import (
    clear_login_failures, log_auth_event, login_is_throttled,
    record_login_failure, hash_email,
)

logger = logging.getLogger('studio.auth')

GENERIC_LOGIN_ERROR = 'Invalid email or password.'


def _safe_next(request, candidate):
    if not candidate:
        return ''
    if not candidate.startswith('/studio/') or '..' in candidate or '\\' in candidate:
        return ''
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return ''


@require_http_methods(['GET', 'POST'])
def login_view(request):
    if is_admin_user(request.user):
        return redirect('staff:dashboard')

    next_url = request.POST.get('next') or request.GET.get('next') or ''
    form = StaffLoginForm(request.POST or None)

    if request.method == 'POST':
        email = (request.POST.get('email') or '').strip().lower()
        password = request.POST.get('password') or ''
        ip = get_client_ip(request)

        if login_is_throttled(email, ip):
            logger.warning(
                'studio login throttled email_hash=%s ip=%s', hash_email(email), ip,
            )
            log_auth_event('staff_login_failed', request=request, email=email, detail='Throttled')
            response = render(request, 'staff/login.html', {
                'form': form, 'next': next_url,
                'error': 'Too many attempts. Please try again later.',
            })
            response.status_code = 429
            return response

        user = authenticate(request, username=email, password=password)
        if user is not None and user.is_active and is_admin_user(user):
            login(request, user)
            request.session.cycle_key()
            clear_login_failures(email)
            log_auth_event('staff_login', request=request, user=user, email=email, detail='Signed in')
            safe_next = _safe_next(request, next_url)
            return redirect(safe_next or reverse('staff:dashboard'))

        record_login_failure(email, ip)
        log_auth_event('staff_login_failed', request=request, email=email, detail='Invalid credentials')
        logger.warning('studio login failed email_hash=%s ip=%s', hash_email(email), ip)
        form.add_error(None, GENERIC_LOGIN_ERROR)

    return render(request, 'staff/login.html', {'form': form, 'next': next_url})


@staff_required
@require_POST
def logout_view(request):
    log_auth_event('staff_logout', request=request, user=request.user,
                   email=getattr(request.user, 'email', ''), detail='Signed out')
    logout(request)
    messages.success(request, 'You have been signed out.')
    return redirect('staff:login')


@staff_required
@require_http_methods(['GET', 'POST'])
def password_change(request):
    form = StaffPasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        # Keeps this session valid; every other session of this user is
        # invalidated automatically because Django checks the auth hash.
        update_session_auth_hash(request, user)
        log_auth_event('staff_password_changed', request=request, user=user,
                       email=user.email, detail='Password changed')
        messages.success(request, 'Your password has been changed.')
        return redirect('staff:dashboard')
    return render(request, 'staff/password_change.html', {'form': form})
