from django import forms

from artworks.models import Category


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'slug', 'description', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'field-input'}),
            'slug': forms.TextInput(attrs={'class': 'field-input'}),
            'description': forms.Textarea(attrs={'class': 'field-input', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Slug is optional in the UI: it is generated from the name when blank.
        self.fields['slug'].required = False

    def clean_slug(self):
        slug = (self.cleaned_data.get('slug') or '').strip().lower()
        if not slug:
            from django.utils.text import slugify
            slug = slugify(self.cleaned_data.get('name') or '')
        if not slug:
            raise forms.ValidationError('Enter a slug or a name that can produce one.')
        return slug
