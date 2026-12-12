import re
from django import forms
from django.core.exceptions import ValidationError
from orders.utils import normalize_email, normalize_phone_mw

PHONE_RE = re.compile(r"^(\+?265|0)?(8[89]|9[0-9])\d{7}$")


def normalize_mw_phone(value: str) -> str:
    v = re.sub(r"[\s\-()]", "", (value or "").strip())
    return v


def validate_mw_phone(value: str):
    v = normalize_mw_phone(value)
    # Accept common Malawi formats: 0999123456, 265999123456, +265999123456, 999123456
    if not PHONE_RE.match(v):
        raise ValidationError('Enter a valid Malawi phone number (e.g. 0999123456 or +265999123456).')
    return v


class CheckoutForm(forms.Form):
    PAYMENT_CHOICES = [
        ('cod', 'Cash on delivery'),
    ]

    customer_name = forms.CharField(max_length=150, label='Full name')
    customer_phone = forms.CharField(max_length=30, label='Phone number')
    customer_email = forms.EmailField(label='Email address')
    delivery_address = forms.CharField(widget=forms.Textarea(attrs={'rows': 4}), label='Delivery address')
    payment_method = forms.ChoiceField(choices=PAYMENT_CHOICES, initial='cod')

    def clean_customer_phone(self):
        value = self.cleaned_data.get('customer_phone', '') or ''
        norm = normalize_phone_mw(value)
        if norm:
            self._norm_phone = norm
            return norm
        return validate_mw_phone(value)

    def clean_delivery_address(self):
        addr = (self.cleaned_data.get('delivery_address') or '').strip()
        if len(addr) < 10:
            raise ValidationError('Please provide a complete delivery address (area/street, town/city, and district).')
        # basic sanity: must contain some letters/numbers
        if not re.search(r'[A-Za-z]', addr) or not re.search(r'\d|[A-Za-z]{3,}', addr):
            raise ValidationError('Please provide a valid delivery address.')
        return addr

    def clean_customer_name(self):
        name = (self.cleaned_data.get('customer_name') or '').strip()
        if len(name) < 2:
            raise ValidationError('Please enter your full name.')
        return name

    def clean_customer_email(self):
        return (self.cleaned_data.get('customer_email') or '').strip().lower()


class OrderTrackForm(forms.Form):
    contact = forms.CharField(max_length=254, label='Phone number or email')

    def clean_contact(self):
        raw = (self.cleaned_data.get('contact') or '').strip()
        if not raw:
            raise ValidationError('Enter the phone number or email address used at checkout.')
        # Determine kind: email or phone
        if '@' in raw:
            # Validate as email
            kind = 'email'
            value = normalize_email(raw)
            if not value:
                raise ValidationError('Enter a valid phone number or email address used at checkout.')
        else:
            # Validate as phone number
            kind = 'phone'
            value = normalize_phone_mw(raw)
            if not value:
                raise ValidationError('Enter a valid phone number or email address used at checkout.')
        # Return a simple namespace-like result
        return kind, value

    def clean(self):
        # order_number is no longer used; contact is the only lookup field
        return super().clean()
