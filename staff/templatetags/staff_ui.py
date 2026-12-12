from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value):
    """Render MWK amounts as 'MWK 150,000'."""
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return 'MWK 0'
    return f'MWK {amount:,.0f}'


@register.filter
def status_tone(status, kind='order'):
    """Map a real status value to a badge tone."""
    status = (status or '').lower()
    if status in ('paid', 'delivered', 'available', 'published', 'active', 'succeeded'):
        return 'success'
    if status in ('cancelled', 'failed', 'exception', 'archived', 'inactive', 'refunded'):
        return 'danger'
    if status in ('shipped', 'out_for_delivery', 'processing', 'initiated', 'reserved'):
        return 'info'
    if status in ('pending', 'draft'):
        return 'warning'
    return 'neutral'


@register.simple_tag(takes_context=True)
def page_url(context, page):
    """Current query string with the page number replaced (filters preserved)."""
    request = context.get('request')
    if request is None:
        return f'?page={page}'
    query = request.GET.copy()
    query['page'] = page
    return '?' + query.urlencode()
