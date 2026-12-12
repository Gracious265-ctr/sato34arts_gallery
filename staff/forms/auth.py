from django import forms
from django.contrib.auth.forms import PasswordChangeForm


class StaffLoginForm(forms.Form):
    email = forms.EmailField(
        label='Email address',
        widget=forms.EmailInput(attrs={
            'class': 'field-input', 'autocomplete': 'username',
            'placeholder': 'you@example.com', 'autofocus': True,
        }),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input', 'autocomplete': 'current-password',
        }),
    )


class StaffPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].widget.attrs.update({'class': 'field-input', 'autocomplete': 'current-password'})
        self.fields['new_password1'].widget.attrs.update({'class': 'field-input', 'autocomplete': 'new-password'})
        self.fields['new_password2'].widget.attrs.update({'class': 'field-input', 'autocomplete': 'new-password'})
