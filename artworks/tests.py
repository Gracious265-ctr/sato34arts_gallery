from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Artwork, ArtworkImage, Category


def make_image_file(name='test.jpg', size=(800, 600), color=(200, 100, 50), fmt='JPEG', content_type='image/jpeg'):
    buf = BytesIO()
    Image.new('RGB', size, color).save(buf, format=fmt)
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type=content_type)


class ArtworkModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Paintings', slug='paintings')

    def test_cover_image_fallback_order(self):
        art = Artwork.objects.create(
            title='Fallback Test',
            description='desc',
            category=self.category,
            price=Decimal('1000.00'),
            availability='available',
            publication='published',
        )
        # No images at all
        self.assertIsNone(art.cover_image)

        # Add a non-primary image -> becomes cover (first image)
        img1 = ArtworkImage.objects.create(artwork=art, image=make_image_file('a.jpg'), is_primary=False)
        self.assertEqual(art.cover_image.name, img1.image.name)

        # Add a primary image -> primary wins over first
        img2 = ArtworkImage.objects.create(artwork=art, image=make_image_file('b.jpg'), is_primary=True)
        art.refresh_from_db()
        # clear cached reverse relation
        art = Artwork.objects.get(pk=art.pk)
        self.assertEqual(art.cover_image.name, img2.image.name)

        # Set primary_photo -> primary_photo wins over everything
        art.primary_photo = make_image_file('primary.jpg')
        art.save()
        art = Artwork.objects.get(pk=art.pk)
        self.assertTrue(art.cover_image.name.startswith('artworks/'))
        self.assertIn('primary', art.cover_image.name)

    def test_only_one_primary_image_allowed(self):
        art = Artwork.objects.create(
            title='Primary Test',
            description='desc',
            category=self.category,
            price=Decimal('1000.00'),
            availability='available',
            publication='published',
        )
        ArtworkImage.objects.create(artwork=art, image=make_image_file('p1.jpg'), is_primary=True)
        with self.assertRaises(ValidationError):
            ArtworkImage.objects.create(artwork=art, image=make_image_file('p2.jpg'), is_primary=True)

    def test_reference_code_auto_generated_unique(self):
        a1 = Artwork.objects.create(
            title='A1', description='d', category=self.category, price=Decimal('1.00'),
            availability='available', publication='published',
        )
        a2 = Artwork.objects.create(
            title='A2', description='d', category=self.category, price=Decimal('1.00'),
            availability='available', publication='published',
        )
        self.assertTrue(a1.reference_code.startswith('SAT-'))
        self.assertTrue(a2.reference_code.startswith('SAT-'))
        self.assertNotEqual(a1.reference_code, a2.reference_code)

    def test_upload_validation_rejects_non_image(self):
        art = Artwork.objects.create(
            title='Bad file', description='d', category=self.category, price=Decimal('1.00'),
            availability='available', publication='published',
        )
        bad = SimpleUploadedFile('not-image.txt', b'hello world', content_type='text/plain')
        img = ArtworkImage(artwork=art, image=bad, is_primary=False)
        with self.assertRaises(ValidationError):
            img.full_clean()

    def test_upload_validation_rejects_oversized_file(self):
        art = Artwork.objects.create(
            title='Big file', description='d', category=self.category, price=Decimal('1.00'),
            availability='available', publication='published',
        )
        # Create a valid-but-large payload (>8MB)
        big = SimpleUploadedFile('big.jpg', b'0' * (8 * 1024 * 1024 + 1), content_type='image/jpeg')
        img = ArtworkImage(artwork=art, image=big, is_primary=False)
        with self.assertRaises(ValidationError):
            img.full_clean()

    def test_upload_validation_rejects_too_small_image(self):
        art = Artwork.objects.create(
            title='Small', description='d', category=self.category, price=Decimal('1.00'),
            availability='available', publication='published',
        )
        small = make_image_file('small.jpg', size=(100, 100))
        img = ArtworkImage(artwork=art, image=small, is_primary=False)
        with self.assertRaises(ValidationError):
            img.full_clean()


class ArtworkViewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Paintings', slug='paintings')

    def test_gallery_renders_and_search_has_no_none(self):
        Artwork.objects.create(
            title='Sunset', description='Nice', category=self.category, price=Decimal('150000.00'),
            availability='available', publication='published', medium='Oil on canvas'
        )
        resp = self.client.get(reverse('artworks:gallery'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'value="None"')
        self.assertContains(resp, 'Sat34Arts Gallery')
        self.assertContains(resp, 'MWK 150,000')

    def test_gallery_search_filters(self):
        Artwork.objects.create(
            title='Sunset', description='Nice', category=self.category, price=Decimal('100.00'),
            availability='available', publication='published',
        )
        Artwork.objects.create(
            title='Moon', description='Dark', category=self.category, price=Decimal('100.00'),
            availability='available', publication='published',
        )
        resp = self.client.get(reverse('artworks:gallery'), {'q': 'Sunset'})
        self.assertContains(resp, 'Sunset')
        self.assertNotContains(resp, 'Moon')
        self.assertContains(resp, 'value="Sunset"')

    def test_gallery_pagination_preserves_filters(self):
        for i in range(12):
            Artwork.objects.create(
                title=f'Art {i}', description='d', category=self.category,
                price=Decimal('1000.00') + i, availability='available', publication='published',
            )
        resp = self.client.get(reverse('artworks:gallery'), {'q': 'Art', 'sort': 'price_low', 'page': 2})
        self.assertEqual(resp.status_code, 200)
        # page links should preserve filters
        self.assertContains(resp, 'q=Art')
        self.assertContains(resp, 'sort=price_low')

    def test_sold_painting_detail_returns_200_with_badge_and_no_add_to_cart(self):
        art = Artwork.objects.create(
            title='Sold One', description='d', category=self.category, price=Decimal('5000.00'),
            availability='sold', publication='published',
        )
        resp = self.client.get(reverse('artworks:detail', args=[art.reference_code]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Original sold')
        self.assertNotContains(resp, 'Add to cart')

    def test_reserved_painting_detail_shows_reserved_and_no_add_to_cart(self):
        art = Artwork.objects.create(
            title='Reserved One', description='d', category=self.category, price=Decimal('5000.00'),
            availability='reserved', publication='published',
        )
        resp = self.client.get(reverse('artworks:detail', args=[art.reference_code]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Reserved')
        self.assertNotContains(resp, 'Add to cart')

    def test_publication_and_availability_rules(self):
        # Availability and publication are independent for inventory:
        # a draft can hold available stock but stays hidden from the public.
        draft = Artwork(
            reference_code='SAT-7001', title='Draft', description='d', category=self.category,
            price=Decimal('5000.00'), availability='available', publication='draft',
        )
        draft.full_clean()
        draft.save()
        self.assertEqual(self.client.get(reverse('artworks:detail', args=[draft.reference_code])).status_code, 404)

        # A reserved painting must stay published.
        archived_reserved = Artwork(
            reference_code='SAT-7002', title='Archived', description='d', category=self.category,
            price=Decimal('5000.00'), availability='reserved', publication='archived',
        )
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            archived_reserved.full_clean()

        # Archived sold records stay hidden too.
        archived_ok = Artwork.objects.create(
            title='Archived Sold', description='d', category=self.category, price=Decimal('5000.00'),
            availability='sold', publication='archived',
        )
        r2 = self.client.get(reverse('artworks:detail', args=[archived_ok.reference_code]))
        self.assertEqual(r2.status_code, 404)

    def test_add_to_cart_rejects_get(self):
        art = Artwork.objects.create(
            title='Cart Art', description='d', category=self.category, price=Decimal('5000.00'),
            availability='available', publication='published',
        )
        resp = self.client.get(reverse('cart:add_to_cart', args=[art.id]))
        self.assertEqual(resp.status_code, 405)
