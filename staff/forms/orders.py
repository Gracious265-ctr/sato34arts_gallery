from decimal import Decimal, InvalidOperation

from django import forms

from deliveries.models import Delivery


class DeliveryStatusForm(forms.Form):
    status = forms.ChoiceField(choices=Delivery.STATUS_CHOICES, widget=forms.Select(attrs={'class': 'field-input'}))
    note = forms.CharField(required=False, max_length=500, widget=forms.Textarea(attrs={
        'class': 'field-input', 'rows': 2, 'placeholder': 'Optional note (visible in the delivery timeline)',
    }))


class CODConfirmForm(forms.Form):
    received_amount = forms.CharField(
        label='Exact amount received (MWK)',
        widget=forms.TextInput(attrs={'class': 'field-input', 'inputmode': 'decimal', 'placeholder': '0.00'}),
    )

    def clean_received_amount(self):
        raw = (self.cleaned_data.get('received_amount') or '').strip().replace(',', '')
        try:
            amount = Decimal(raw)
        except (InvalidOperation, ValueError):
            raise forms.ValidationError('Enter a valid amount.')
        if amount < 0:
            raise forms.ValidationError('Enter a valid amount.')
        return amount


class OrderCancelForm(forms.Form):
    reason = forms.CharField(
        min_length=5, max_length=500,
        widget=forms.Textarea(attrs={'class': 'field-input', 'rows': 3, 'placeholder': 'Why is this order being cancelled?'}),
    )


class OrderNoteForm(forms.Form):
    note = forms.CharField(
        min_length=2, max_length=1000,
        widget=forms.Textarea(attrs={'class': 'field-input', 'rows': 3, 'placeholder': 'Internal note (never shown to the customer)'}),
    )
