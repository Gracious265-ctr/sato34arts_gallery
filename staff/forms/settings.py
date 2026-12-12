from django import forms

from gallery.models import GalleryProfile


class GallerySettingsForm(forms.ModelForm):
    class Meta:
        model = GalleryProfile
        fields = [
            'tagline', 'about_text', 'contact_email', 'contact_phone',
            'business_address', 'facebook_url', 'instagram_url', 'whatsapp_url',
            'shipping_policy', 'return_policy', 'default_delivery_charge', 'logo',
        ]
        widgets = {
            'tagline': forms.TextInput(attrs={'class': 'field-input'}),
            'about_text': forms.Textarea(attrs={'class': 'field-input', 'rows': 5}),
            'contact_email': forms.EmailInput(attrs={'class': 'field-input'}),
            'contact_phone': forms.TextInput(attrs={'class': 'field-input'}),
            'business_address': forms.Textarea(attrs={'class': 'field-input', 'rows': 3}),
            'facebook_url': forms.URLInput(attrs={'class': 'field-input', 'placeholder': 'https://'}),
            'instagram_url': forms.URLInput(attrs={'class': 'field-input', 'placeholder': 'https://'}),
            'whatsapp_url': forms.URLInput(attrs={'class': 'field-input', 'placeholder': 'https://'}),
            'shipping_policy': forms.Textarea(attrs={'class': 'field-input', 'rows': 4}),
            'return_policy': forms.Textarea(attrs={'class': 'field-input', 'rows': 4}),
            'default_delivery_charge': forms.NumberInput(attrs={'class': 'field-input', 'step': '0.01', 'min': '0'}),
            'logo': forms.ClearableFileInput(attrs={'class': 'field-input', 'accept': 'image/png,image/jpeg,image/webp'}),
        }
