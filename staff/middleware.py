from django.conf import settings

from orders.utils import is_admin_user


class StaffSessionIdleTimeoutMiddleware:
    """Expire staff sessions after a configurable period of inactivity.

    Every request from an admin resets the expiry, so the session dies only
    after STAFF_SESSION_IDLE_TIMEOUT seconds without activity. Anonymous
    shopping sessions keep the normal SESSION_COOKIE_AGE.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated and is_admin_user(user):
            timeout = getattr(settings, 'STAFF_SESSION_IDLE_TIMEOUT', 7200)
            request.session.set_expiry(timeout)
        return self.get_response(request)
