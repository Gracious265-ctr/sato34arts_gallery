from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class StaffCreateForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'field-input'}))
    first_name = forms.CharField(max_length=150, required=False, widget=forms.TextInput(attrs={'class': 'field-input'}))
    last_name = forms.CharField(max_length=150, required=False, widget=forms.TextInput(attrs={'class': 'field-input'}))
    password1 = forms.CharField(label='Temporary password', widget=forms.PasswordInput(attrs={'class': 'field-input', 'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Confirm temporary password', widget=forms.PasswordInput(attrs={'class': 'field-input', 'autocomplete': 'new-password'}))

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get('password1'), cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'Passwords do not match.')
        if p1 and p2 and p1 == p2:
            temp_user = User(email=cleaned.get('email') or '', username=cleaned.get('email') or '')
            try:
                validate_password(p1, user=temp_user)
            except ValidationError as exc:
                self.add_error('password1', exc)
        return cleaned


class StaffSetPasswordForm(forms.Form):
    password1 = forms.CharField(label='New password', widget=forms.PasswordInput(attrs={'class': 'field-input', 'autocomplete': 'new-password'}))
    password2 = forms.CharField(label='Confirm new password', widget=forms.PasswordInput(attrs={'class': 'field-input', 'autocomplete': 'new-password'}))

    def __init__(self, *args, target_user=None, **kwargs):
        self.target_user = target_user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get('password1'), cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'Passwords do not match.')
        if p1 and p2 and p1 == p2:
            try:
                validate_password(p1, user=self.target_user)
            except ValidationError as exc:
                self.add_error('password1', exc)
        return cleaned
