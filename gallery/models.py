from django.db import models


class GalleryProfile(models.Model):
    """Singleton with the gallery's public business details and policies."""

    brand_name = models.CharField(max_length=100, default='Sat34Arts Gallery', editable=False)
    tagline = models.CharField(max_length=200, blank=True)
    about_text = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    business_address = models.TextField(blank=True)
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    whatsapp_url = models.URLField(blank=True)
    shipping_policy = models.TextField(blank=True)
    return_policy = models.TextField(blank=True)
    default_delivery_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    logo = models.ImageField(upload_to='gallery/', blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'gallery profile'
        verbose_name_plural = 'gallery profile'

    def __str__(self):
        return self.brand_name

    def save(self, *args, **kwargs):
        # Enforce the singleton row.
        self.pk = 1
        self.brand_name = 'Sat34Arts Gallery'
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
