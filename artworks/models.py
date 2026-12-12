import os
import re

from io import BytesIO
from django.core.files.base import ContentFile
from django.db import models, transaction
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Q

REFERENCE_CODE_RE = re.compile(r'^SAT-\d{4,}$')


class Category(models.Model):
    """
    Category for classifying artworks.
    """
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'artworks'
        verbose_name = 'category'
        verbose_name_plural = 'categories'
        ordering = ['name']

    def clean(self):
        super().clean()
        if self.name:
            self.name = self.name.strip()
        if self.slug:
            self.slug = self.slug.strip().lower()
        if not self.name:
            raise ValidationError({'name': 'Category name is required.'})
        if not self.slug:
            raise ValidationError({'slug': 'Category slug is required.'})

    def save(self, *args, **kwargs):
        if self.name:
            self.name = self.name.strip()
        if self.slug:
            self.slug = self.slug.strip().lower()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


def validate_artwork_image(image):
    """Validate uploaded artwork images (type, size, dimensions)."""
    if not image:
        return
    # Size limit
    max_bytes = 8 * 1024 * 1024  # 8 MB
    size = getattr(image, 'size', None)
    if size and size > max_bytes:
        raise ValidationError("Image file is too large. Maximum size is 8 MB.")

    # Content type / extension
    valid_content_types = {'image/jpeg', 'image/png', 'image/webp'}
    valid_exts = {'.jpg', '.jpeg', '.png', '.webp'}
    content_type = getattr(getattr(image, 'file', None), 'content_type', '') or getattr(image, 'content_type', '')
    name = getattr(image, 'name', '') or ''
    ext = os.path.splitext(name.lower())[1]
    if content_type:
        if content_type.lower() not in valid_content_types:
            raise ValidationError("Unsupported image type. Please upload a JPEG, PNG, or WebP image.")
    elif ext and ext not in valid_exts:
        raise ValidationError("Unsupported image type. Please upload a JPEG, PNG, or WebP image.")

    # Dimensions
    try:
        pos = image.tell() if hasattr(image, 'tell') else None
        image.seek(0)
        from PIL import Image as PILImage
        img = PILImage.open(image)
        img.verify()
        # reopen for size after verify
        image.seek(0)
        img = PILImage.open(image)
        width, height = img.size
        if max(width, height) < 600:
            raise ValidationError("Image is too small. The longest side must be at least 600 pixels.")
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("Invalid image file. Please upload a valid JPEG, PNG, or WebP image.")
    finally:
        try:
            if pos is not None:
                image.seek(pos)
            else:
                image.seek(0)
        except Exception:
            pass




def _make_resized_image(image_field, max_side, suffix):
    """
    Return a ContentFile with a resized copy (JPEG) of image_field.
    Uses Pillow (already installed). Keeps aspect ratio; never upscales.
    """
    if not image_field:
        return None
    try:
        from PIL import Image, ImageOps
        image_field.open('rb')
        img = Image.open(image_field)
        img = ImageOps.exif_transpose(img)
        img.load()
        # convert to RGB for JPEG
        if img.mode in ('RGBA', 'P'):
            bg = Image.new('RGB', img.size, (245, 245, 244))
            if img.mode == 'P':
                img = img.convert('RGBA')
            bg.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
            img = bg
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        w, h = img.size
        longest = max(w, h)
        if longest > max_side:
            scale = max_side / float(longest)
            new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            img = img.resize(new_size, Image.LANCZOS)

        buf = BytesIO()
        img.save(buf, format='JPEG', quality=85, optimize=True)
        buf.seek(0)
        base = os.path.splitext(os.path.basename(image_field.name))[0]
        return ContentFile(buf.read(), name=f"{base}_{suffix}.jpg")
    except Exception:
        return None
    finally:
        try:
            image_field.seek(0)
        except Exception:
            pass

class Artwork(models.Model):
    """
    Primary model for an artwork/painting.
    """
    AVAILABILITY_CHOICES = [
        ('available', 'Available'),
        ('reserved', 'Reserved'),
        ('sold', 'Sold'),
    ]
    PUBLICATION_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('archived', 'Archived'),
    ]

    reference_code = models.CharField(max_length=20, unique=True, blank=True, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='artworks',
        verbose_name='category'
    )
    price = models.DecimalField(max_digits=12, decimal_places=2)
    availability = models.CharField(
        max_length=20,
        choices=AVAILABILITY_CHOICES,
        default='available'
    )
    publication = models.CharField(
        max_length=20,
        choices=PUBLICATION_CHOICES,
        default='draft'
    )
    primary_photo = models.ImageField(upload_to='artworks/%Y/%m/', null=True, blank=True, validators=[validate_artwork_image])
    primary_photo_display = models.ImageField(upload_to='artworks/%Y/%m/display/', null=True, blank=True, editable=False)
    primary_photo_card = models.ImageField(upload_to='artworks/%Y/%m/cards/', null=True, blank=True, editable=False)
    medium = models.CharField(max_length=100, blank=True)
    dimensions = models.CharField(max_length=50, blank=True)
    year_created = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = 'artworks'
        verbose_name = 'artwork'
        verbose_name_plural = 'artworks'
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(reference_code__regex=r'^SAT-\d{4,}$'),
                name='artworks_reference_code_sat_format',
            ),
            models.CheckConstraint(
                condition=~Q(availability='reserved') | Q(publication='published'),
                name='artworks_reserved_requires_published',
            ),
        ]

    def clean(self):
        """
        Keep publication and availability independent, but block nonsensical states.
        Draft/archived paintings cannot be available or reserved.
        """
        super().clean()
        if self.title:
            self.title = self.title.strip()
        if self.reference_code:
            self.reference_code = self.reference_code.strip().upper()
            if not REFERENCE_CODE_RE.match(self.reference_code):
                raise ValidationError({'reference_code': 'Reference code must use SAT-0001 format.'})
        if self.primary_photo:
            validate_artwork_image(self.primary_photo)
        if self.price is None or self.price < 0:
            raise ValidationError({'price': 'A valid non-negative price is required.'})
        if self.dimensions:
            self.dimensions = self.dimensions.strip()
        if self.year_created is not None and (self.year_created < 1900 or self.year_created > 2100):
            raise ValidationError({'year_created': 'Year created must be realistic.'})
        if self.publication in ('draft', 'archived') and self.availability == 'reserved':
            raise ValidationError({
                'publication': 'A reserved artwork must stay published. Publish it or release the reservation first.'
            })
        if self.availability == 'reserved' and self.publication != 'published':
            raise ValidationError({
                'publication': 'Only published artworks can be Reserved.'
            })

    def save(self, *args, **kwargs):
        """
        Run full clean() before saving to enforce invariants.
        Also auto-generate unique SAT-XXXX reference codes.
        """
        # Normalize before validation/generation.
        if self.title:
            self.title = self.title.strip()
        if self.reference_code:
            self.reference_code = self.reference_code.strip().upper()

        # Auto-generate reference code if missing
        if not self.reference_code:
            prefix = "SAT-"
            with transaction.atomic():
                last = (
                    Artwork.objects
                    .select_for_update()
                    .filter(reference_code__startswith=prefix)
                    .order_by('-reference_code')
                    .values_list('reference_code', flat=True)
                    .first()
                )
                next_num = 1
                if last and REFERENCE_CODE_RE.match(last):
                    try:
                        next_num = int(last.split('-')[-1]) + 1
                    except Exception:
                        next_num = 1
                candidate = f"{prefix}{next_num:04d}"
                while Artwork.objects.filter(reference_code=candidate).exists():
                    next_num += 1
                    candidate = f"{prefix}{next_num:04d}"
                self.reference_code = candidate

        # Generate resized renditions when primary photo is new/changed.
        if self.primary_photo:
            needs = False
            if not self.pk:
                needs = True
            else:
                try:
                    old = Artwork.objects.filter(pk=self.pk).only('primary_photo').first()
                    needs = (not old) or (old.primary_photo.name != self.primary_photo.name)
                except Exception:
                    needs = True
            if needs or not self.primary_photo_display or not self.primary_photo_card:
                try:
                    display = _make_resized_image(self.primary_photo, 1600, 'display')
                    card = _make_resized_image(self.primary_photo, 600, 'card')
                    if display:
                        self.primary_photo_display.save(display.name, display, save=False)
                    if card:
                        self.primary_photo_card.save(card.name, card, save=False)
                except Exception:
                    # Don't block saving the original if rendition generation/storage fails.
                    pass
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def is_available(self):
        return self.availability == 'available' and self.publication == 'published'

    @property
    def is_sold(self):
        return self.availability == 'sold'

    @property
    def is_reserved(self):
        return self.availability == 'reserved'

    @property
    def cover_image(self):
        """
        Return the main image to display:
        1. primary_photo if available
        2. ArtworkImage with is_primary=True
        3. First ArtworkImage
        4. None
        """
        if self.primary_photo:
            return self.primary_photo
        primary_img = self.images.filter(is_primary=True).first()
        if primary_img and primary_img.image:
            return primary_img.image
        first_img = self.images.first()
        if first_img and first_img.image:
            return first_img.image
        return None

    @property
    def cover_image_display(self):
        """Preferred display-size image (detail)."""
        if self.primary_photo_display:
            return self.primary_photo_display
        if self.primary_photo:
            return self.primary_photo
        primary_img = self.images.filter(is_primary=True).first()
        if primary_img:
            return primary_img.image_display or primary_img.image
        first_img = self.images.first()
        if first_img:
            return first_img.image_display or first_img.image
        return None

    @property
    def cover_image_card(self):
        """Preferred card-size image (listings)."""
        if self.primary_photo_card:
            return self.primary_photo_card
        if self.primary_photo:
            return self.primary_photo
        primary_img = self.images.filter(is_primary=True).first()
        if primary_img:
            return primary_img.image_card or primary_img.image
        first_img = self.images.first()
        if first_img:
            return first_img.image_card or first_img.image
        return None

    @property
    def cover_image_url(self):
        """URL version of cover_image for easy template use."""
        img = self.cover_image
        if img:
            return img.url if hasattr(img, 'url') else None
        return None


class ArtworkImage(models.Model):
    """
    Additional images for an artwork.
    """
    artwork = models.ForeignKey(
        Artwork,
        on_delete=models.CASCADE,
        related_name='images'
    )
    image = models.ImageField(upload_to='artworks/%Y/%m/', validators=[validate_artwork_image])
    image_display = models.ImageField(upload_to='artworks/%Y/%m/display/', blank=True, null=True, editable=False)
    image_card = models.ImageField(upload_to='artworks/%Y/%m/cards/', blank=True, null=True, editable=False)
    caption = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    upload_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = 'artworks'
        verbose_name = 'artwork image'
        verbose_name_plural = 'artwork images'
        ordering = ['-is_primary', 'upload_date']

    def clean(self):
        """
        Ensure only one primary image per artwork.
        """
        super().clean()
        # Validate image
        if self.image:
            validate_artwork_image(self.image)
        if self.is_primary and self.artwork_id:
            # Check if another image for the same artwork is already primary
            existing = ArtworkImage.objects.filter(
                artwork_id=self.artwork_id,
                is_primary=True
            )
            # Exclude self if we're updating
            if self.pk:
                existing = existing.exclude(pk=self.pk)
            if existing.exists():
                raise ValidationError({
                    'is_primary': "Only one primary image is allowed per artwork."
                })

    def save(self, *args, **kwargs):
        """
        Run full clean() before saving to enforce constraints.
        """
        # Generate resized renditions when image is new/changed.
        if self.image:
            needs = False
            if not self.pk:
                needs = True
            else:
                try:
                    old = ArtworkImage.objects.filter(pk=self.pk).only('image').first()
                    needs = (not old) or (old.image.name != self.image.name)
                except Exception:
                    needs = True
            if needs or not self.image_display or not self.image_card:
                try:
                    display = _make_resized_image(self.image, 1600, 'display')
                    card = _make_resized_image(self.image, 600, 'card')
                    if display:
                        self.image_display.save(display.name, display, save=False)
                    if card:
                        self.image_card.save(card.name, card, save=False)
                except Exception:
                    # Don't block saving the original if rendition generation/storage fails.
                    pass
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Image for {self.artwork.title}"
