from django import forms

from payments.models import Payment


class ReportFilterForm(forms.Form):
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'field-input', 'type': 'date'}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'field-input', 'type': 'date'}),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[('', 'All payment statuses')] + list(Payment.STATUS_CHOICES),
        widget=forms.Select(attrs={'class': 'field-input'}),
    )

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('start_date'), cleaned.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', 'The end date must be on or after the start date.')
        return cleaned
