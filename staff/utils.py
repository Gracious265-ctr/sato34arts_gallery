"""Shared helpers for the staff area: throttling and auth audit events."""

import hashlib
import logging

from django.core.cache import cache

logger = logging.getLogger('studio.auth')

LOGIN_EMAIL_LIMIT = 5
LOGIN_IP_LIMIT = 20
LOGIN_WINDOW_SECONDS = 15 * 60


def hash_email(email):
    """Short, non-reversible identifier suitable for logs and audit rows."""
    normalized = (email or '').strip().lower()
    return hashlib.sha256(normalized.encode('utf-8')).hexdigest()[:12]


def _email_key(email):
    return f'studio-login:email:{hash_email(email)}'


def _ip_key(ip):
    return f'studio-login:ip:{ip or "unknown"}'


def _increment(key, window):
    """Atomically bump a fixed-window counter."""
    if cache.add(key, 1, window):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        # Key expired between add and incr.
        cache.add(key, 1, window)
        return 1


def login_is_throttled(email, ip):
    email_count = cache.get(_email_key(email)) or 0
    ip_count = cache.get(_ip_key(ip)) or 0
    return email_count >= LOGIN_EMAIL_LIMIT or ip_count >= LOGIN_IP_LIMIT


def record_login_failure(email, ip):
    if email:
        _increment(_email_key(email), LOGIN_WINDOW_SECONDS)
    if ip:
        _increment(_ip_key(ip), LOGIN_WINDOW_SECONDS)


def clear_login_failures(email):
    cache.delete(_email_key(email))


def log_auth_event(action, request=None, user=None, email='', detail=''):
    """Write an authentication event to the audit log (never passwords)."""
    from system_audit.models import AuditLog
    from system_audit.utils import get_client_ip

    try:
        AuditLog.objects.create(
            user=user if (user is not None and getattr(user, 'is_authenticated', False)) else None,
            action=action,
            model_name='CustomUser',
            object_id=str(getattr(user, 'pk', '') or ''),
            object_repr=f'{detail or action} ({hash_email(email)})'[:200],
            ip_address=get_client_ip(request),
            user_agent=(request.META.get('HTTP_USER_AGENT', '') if request else '')[:1000],
        )
    except Exception:
        logger.exception('Could not write auth audit event %s', action)


def audit_entries_for_order(order):
    """All audit rows that belong to one order (order, its delivery, its payment)."""
    from django.db.models import Q
    from system_audit.models import AuditLog

    condition = Q(model_name='Order', object_id=str(order.pk))
    delivery = getattr(order, 'delivery', None)
    if delivery is not None:
        condition |= Q(model_name='Delivery', object_id=str(delivery.pk))
    payment = getattr(order, 'payment', None)
    if payment is not None:
        condition |= Q(model_name='Payment', object_id=str(payment.pk))
    return AuditLog.objects.filter(condition).select_related('user').order_by('-timestamp')
