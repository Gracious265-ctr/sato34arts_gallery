from functools import wraps

from django.http import Http404

from orders.utils import is_admin_user


def staff_required(view_func):
    """Allow only active admin/staff users; everybody else gets a 404.

    The studio must not reveal itself to anonymous visitors or customers,
    so we never redirect to a login page from a protected studio URL.
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_admin_user(request.user):
            raise Http404
        return view_func(request, *args, **kwargs)

    return _wrapped


def superuser_required(view_func):
    """Allow only active superusers (staff accounts management)."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_active and request.user.is_superuser):
            raise Http404
        return view_func(request, *args, **kwargs)

    return _wrapped
