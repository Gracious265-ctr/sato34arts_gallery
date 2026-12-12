from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse

from orders.utils import is_admin_user


def audit_log_list(request):
    """Legacy staff audit URL: 301 to the studio for admins, 404 otherwise."""
    if not is_admin_user(request.user):
        raise Http404
    return redirect(reverse('staff:audit_list'), permanent=True)
