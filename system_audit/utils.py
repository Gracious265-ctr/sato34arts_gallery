from .models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    from orders.utils import get_client_ip as shared_client_ip
    return shared_client_ip(request)


def log_audit(*, request=None, user=None, action, instance, changed_field='', old_value='', new_value='', object_repr=None):
    """Best-effort audit log write; never breaks core flow."""
    try:
        actor = user
        if actor is None and request is not None:
            actor = getattr(request, 'user', None)
            if actor is not None and not getattr(actor, 'is_authenticated', False):
                actor = None
        AuditLog.objects.create(
            user=actor,
            action=action,
            model_name=instance.__class__.__name__,
            object_id=str(getattr(instance, 'pk', '')),
            object_repr=(object_repr or str(instance))[:200],
            changed_field=changed_field or '',
            old_value='' if old_value is None else str(old_value),
            new_value='' if new_value is None else str(new_value),
            ip_address=get_client_ip(request),
            user_agent=(request.META.get('HTTP_USER_AGENT', '') if request else '')[:1000],
        )
    except Exception:
        # Audit logging must not break business operations.
        return
