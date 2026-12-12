from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse

from orders.utils import is_admin_user


def legacy_redirect(request, target_name):
    """301 to the studio equivalent for admins; 404 for everyone else."""
    if not is_admin_user(request.user):
        raise Http404
    return redirect(reverse(target_name), permanent=True)
