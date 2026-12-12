from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from artworks.models import Artwork, ArtworkImage, Category


class PaintingForm(forms.ModelForm):
    class Meta:
        model = Artwork
        fields = [
            'title', 'description', 'category', 'price', 'medium',
            'dimensions', 'year_created', 'primary_photo',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'class': 'field-input'}),
            'description': forms.Textarea(attrs={'class': 'field-input', 'rows': 5}),
            'category': forms.Select(attrs={'class': 'field-input'}),
            'price': forms.NumberInput(attrs={'class': 'field-input', 'step': '0.01', 'min': '0'}),
            'medium': forms.TextInput(attrs={'class': 'field-input', 'placeholder': 'e.g. Oil on canvas'}),
            'dimensions': forms.TextInput(attrs={'class': 'field-input', 'placeholder': 'e.g. 60 x 80 cm'}),
            'year_created': forms.NumberInput(attrs={'class': 'field-input', 'min': '1900', 'max': '2100'}),
            'primary_photo': forms.ClearableFileInput(attrs={'class': 'field-input', 'accept': 'image/jpeg,image/png,image/webp'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.all().order_by('name')

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is not None and price < 0:
            raise forms.ValidationError('Enter a non-negative price.')
        # Price is frozen while a painting is reserved or sold.
        if self.instance and self.instance.pk and price != self.instance.price:
            if self.instance.availability in ('reserved', 'sold'):
                raise forms.ValidationError(
                    'The price cannot be changed while the painting is reserved or sold.'
                )
        return price


class ArtworkImageForm(forms.ModelForm):
    class Meta:
        model = ArtworkImage
        fields = ['image', 'caption', 'is_primary']
        widgets = {
            'image': forms.ClearableFileInput(attrs={'class': 'field-input', 'accept': 'image/jpeg,image/png,image/webp'}),
            'caption': forms.TextInput(attrs={'class': 'field-input', 'placeholder': 'Optional caption'}),
        }


class BaseArtworkImageFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        primaries = 0
        for form in self.forms:
            if not getattr(form, 'cleaned_data', None):
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            if form.cleaned_data.get('is_primary'):
                primaries += 1
        if primaries > 1:
            raise forms.ValidationError('Only one image can be marked as primary.')


ArtworkImageFormSet = inlineformset_factory(
    Artwork,
    ArtworkImage,
    form=ArtworkImageForm,
    formset=BaseArtworkImageFormSet,
    extra=3,
    can_delete=True,
)
