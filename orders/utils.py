import re
import hashlib
import logging

from django.conf import settings
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import Order

logger = logging.getLogger('orders.tracking')


def get_trusted_proxy_count():
    """Return number of leading X-Forwarded-For segments to trust, or None."""
    val = getattr(settings, 'TRUSTED_PROXY_COUNT', 0)
    try:
        n = int(val)
        return max(0, min(n, 10))
    except (ValueError, TypeError):
        return 0


def get_client_ip(request):
    """Determine the client IP, honouring X-Forwarded-For only behind trusted proxies.

    With N trusted proxies the client address is the Nth entry from the right
    of the header (each proxy appends the address it received the request from).
    """
    remote = request.META.get('REMOTE_ADDR', 'unknown')
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        parts = [p.strip() for p in xff.split(',') if p.strip()]
        n = get_trusted_proxy_count()
        if n > 0 and parts:
            if n <= len(parts):
                return parts[-n]
            return parts[0]
    return remote


def is_rate_limited(request, action: str, limit: int, window_seconds: int) -> bool:
    """Fixed-window rate throttle by client IP only (session-independent)."""
    ip = get_client_ip(request)
    key = f"rl:{action}:{ip}"
    # Use atomic add + check
    added = cache.add(key, 1, window_seconds)
    if added:
        # First request in this window
        return False
    else:
        # Already exists, increment and check
        try:
            count = cache.incr(key)
        except Exception:
            count = cache.get(key)
        if count > limit:
            return True
        return False



def get_order_for_request_or_404(request, order_pk=None, order_number=None, token=None):
    """Authorize order access: admin/staff OR valid token (guest confirmation link)."""
    from .models import Order
    from .utils import is_admin_user

    if order_number:
        order = get_object_or_404(Order, order_number=order_number)
    else:
        order = get_object_or_404(Order, pk=order_pk)

    if is_admin_user(request.user):
        return order
    # Allow token access (guest confirmation link)
    if token and order.access_token and token == order.access_token:
        return order
    raise Http404("Order not found")

def normalize_phone_mw(value: str) -> str:
    """
    Normalize a Malawi phone number to canonical form +265XXXXXXXXX.

    Accepts:
      - Spaces, hyphens, parentheses (stripped)
      - Prefixes: +265, 265, 0, or a bare 9-digit number

    Validated against strict regex: 9 digits starting with 8[89] or 9[0-9].

    Returns the canonical +265 form, or None if invalid.
    """
    v = re.sub(r'[\s\-()]', '', (value or '').strip())
    if not v:
        return None

    # Extract the numeric part
    if v.startswith('+265'):
        num = v[4:]
    elif v.startswith('265'):
        num = v[3:]
    elif v.startswith('0'):
        # Local format 0999... -> +265999...
        num = v[1:]
    else:
        # Bare number, must be exactly 9 digits
        num = v

    # Must be exactly 9 digits starting with 8[89] or 9[0-9]
    if re.match(r'^(?:8[89]|9[0-9])\d{7}$', num):
        return f'+265{num}'
    return None


def normalize_email(value: str) -> str:
    """Normalize email: strip whitespace and lowercase."""
    return (value or '').strip().lower()


def track_order_log(logger_name: str, contact_raw: str, contact_hash: str, action: str, detail: str = ''):
    """
    Log a tracking event with a SHA-256 prefix of the contact value.

    Only a short hash prefix is logged, never the raw phone or email.
    """
    logger = logging.getLogger(logger_name)
    msg = f'tracking_action={action} contact_hash={contact_hash[:8]} detail={detail}'
    logger.warning(msg)


def reset_rate_limit_ip(request):
    """Reset the rate limit counter for the current IP (used after window expires)."""
    ip = get_client_ip(request)
    key = f"rl_track:{ip}"
    cache.delete(key)


def is_valid_cod_amount(order, amount: str) -> bool:
    """
    Validate that a COD confirmation amount matches the order total exactly.
    Returns True if the amount matches, False otherwise.
    """
    from decimal import Decimal
    try:
        amt = Decimal(str(amount))
        expected = order.total_with_delivery
        # Use exact Decimal comparison
        return amt == expected
    except (ValueError, TypeError):
        return False



def phones_match(a: str, b: str) -> bool:
    na, nb = normalize_phone(a), normalize_phone(b)
    if not na or not nb:
        return False
    # Compare by last 9 digits to tolerate country code/leading zero variants
    return na[-9:] == nb[-9:]


def is_admin_user(user):
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and (user.is_staff or user.is_superuser or getattr(user, "is_administrator", False))
    )


def staff_required(view_func):
    """Allow only active staff/administrators; everyone else gets a 404.

    Hiding staff URLs from customers (rather than redirecting to a login page)
    avoids advertising the back office entrance.
    """
    from functools import wraps
    from django.http import Http404

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_admin_user(request.user):
            raise Http404
        return view_func(request, *args, **kwargs)

    return _wrapped


def calculate_delivery_charge(*, delivery_address: str, subtotal):
    """Server-side delivery calculation (COD delivery-only).

    Uses the GalleryProfile default delivery charge when the singleton
    exists, falling back to the settings value.
    """
    from decimal import Decimal
    from django.conf import settings

    fee = None
    try:
        from gallery.models import GalleryProfile
        profile = GalleryProfile.objects.filter(pk=1).first()
        if profile is not None:
            fee = profile.default_delivery_charge
    except Exception:
        fee = None
    if fee is None:
        fee = getattr(settings, "DEFAULT_DELIVERY_CHARGE_MWK", Decimal("0.00"))
    try:
        fee = Decimal(str(fee))
    except Exception:
        fee = Decimal("0.00")
    if fee < 0:
        fee = Decimal("0.00")
    return fee.quantize(Decimal("0.01"))