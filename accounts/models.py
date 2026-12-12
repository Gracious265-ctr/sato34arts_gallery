from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser


class CustomUser(AbstractUser):
    """
    Custom user model using email as the unique identifier.
    """
    email = models.EmailField(unique=True)
    is_customer = models.BooleanField(default=True)
    is_administrator = models.BooleanField(default=False)
    phone_number = models.CharField(max_length=30, blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']

    def save(self, *args, **kwargs):
        # Enforce strict role boundary.
        # Any administrator/staff/superuser is treated as back-office admin, never a customer.
        # Public registration paths must never set these flags.
        if self.is_superuser or self.is_administrator or self.is_staff:
            self.is_administrator = True
            self.is_staff = True
            # Preserve superuser if explicitly set; admin flag alone does not imply superuser.
            self.is_customer = False
        else:
            self.is_customer = True
            self.is_administrator = False
            self.is_staff = False
            self.is_superuser = False
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

    class Meta:
        verbose_name = 'user'
        verbose_name_plural = 'users'


class CustomerAddress(models.Model):
    """
    Saved delivery address for a customer.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='addresses',
        verbose_name='user'
    )
    label = models.CharField(max_length=50, blank=True, help_text="e.g. Home, Office")
    recipient_name = models.CharField(max_length=100, blank=True)
    phone_number = models.CharField(max_length=30, blank=True)
    line1 = models.CharField(max_length=255, verbose_name='address line 1')
    line2 = models.CharField(max_length=255, blank=True, verbose_name='address line 2')
    city = models.CharField(max_length=100)
    region = models.CharField(max_length=100, blank=True, verbose_name='region/state')
    country = models.CharField(max_length=100, default='Malawi')
    postal_code = models.CharField(max_length=20, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'customer address'
        verbose_name_plural = 'customer addresses'
        ordering = ['-is_default', '-updated_at']

    def __str__(self):
        label = f"{self.label}: " if self.label else ""
        return f"{label}{self.line1}, {self.city}"

    @property
    def full_address(self):
        parts = [
            self.recipient_name,
            self.line1,
            self.line2,
            self.city,
            self.region,
            self.postal_code,
            self.country,
        ]
        if self.phone_number:
            parts.append(f"Phone: {self.phone_number}")
        return ", ".join([p for p in parts if p])

    @staticmethod
    def parse_address(text: str) -> dict:
        """Parse a free-form address string into structured dict.

        Handles formats like:
        - 'Area 1, Lilongwe, Malawi'
        - 'Area 1\nLilongwe\nMalawi'
        - 'Area 1, Lilongwe, Central, Malawi, 12345'
        Returns dict with: line1, line2, city, region, country, postal_code
        """
        if not text:
            return {'line1': '', 'line2': '', 'city': '', 'region': '', 'country': 'Malawi', 'postal_code': ''}

        # Normalize: replace newlines with commas
        text = text.replace('\n', ',')
        # Split by comma
        parts = [p.strip() for p in text.split(',')]

        # Malawi addresses typically: area, city, region/state, country, postal_code
        # We'll try to detect the structure
        result = {'line1': '', 'line2': '', 'city': '', 'region': '', 'country': 'Malawi', 'postal_code': ''}

        if len(parts) >= 1:
            result['line1'] = parts[0]
        if len(parts) >= 2:
            result['city'] = parts[1]
        if len(parts) >= 3:
            result['region'] = parts[2]
        if len(parts) >= 4:
            result['country'] = parts[3]
        if len(parts) >= 5:
            result['postal_code'] = parts[4]

        return result

    class Meta:
        verbose_name = 'customer address'
        verbose_name_plural = 'customer addresses'
        ordering = ['-is_default', '-updated_at']