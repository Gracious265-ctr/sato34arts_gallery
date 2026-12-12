from decimal import Decimal

from django.urls import reverse

from artworks.models import Artwork, Category
from gallery.models import GalleryProfile
from orders.models import Order

from .base import StaffTestBase


class GallerySettingsTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.login_staff()

    def test_saved_values_appear_in_public_footer_about_and_contact(self):
        resp = self.client.post(reverse('staff:gallery_settings'), {
            'tagline': 'Unique paintings from Malawi',
            'about_text': 'A studio built around original work.',
            'contact_email': 'hello@sat34arts.test',
            'contact_phone': '+265 999 000 111',
            'business_address': 'Area 10, Lilongwe',
            'default_delivery_charge': '3500.00',
            'shipping_policy': 'Delivery only, nationwide.',
            'return_policy': 'Contact us within 7 days.',
        })
        self.assertEqual(resp.status_code, 302)

        gallery = self.client.get(reverse('artworks:gallery')).content.decode()
        self.assertIn('Unique paintings from Malawi', gallery)
        self.assertIn('hello@sat34arts.test', gallery)

        about = self.client.get(reverse('artworks:about')).content.decode()
        self.assertIn('A studio built around original work.', about)

        contact = self.client.get(reverse('artworks:contact')).content.decode()
        self.assertIn('hello@sat34arts.test', contact)
        self.assertIn('+265 999 000 111', contact)
        self.assertIn('Delivery only, nationwide.', contact)

        self.assertEqual(GalleryProfile.load().default_delivery_charge, Decimal('3500.00'))

    def test_empty_values_fall_back_cleanly(self):
        profile = GalleryProfile.load()
        profile.tagline = ''
        profile.about_text = ''
        profile.contact_email = ''
        profile.contact_phone = ''
        profile.business_address = ''
        profile.save()

        about = self.client.get(reverse('artworks:about')).content.decode()
        self.assertIn('Each painting in this collection is an original work', about)

        contact = self.client.get(reverse('artworks:contact')).content.decode()
        self.assertIn('based in Malawi', contact)

        gallery = self.client.get(reverse('artworks:gallery')).content.decode()
        self.assertIn('Original artwork, presented with care', gallery)

    def test_delivery_charge_setting_is_used_at_checkout(self):
        profile = GalleryProfile.load()
        profile.default_delivery_charge = Decimal('5000.00')
        profile.save()

        category = Category.objects.create(name='Delivery', slug='delivery')
        painting = Artwork.objects.create(
            title='Delivery Painting', description='d', category=category,
            price=Decimal('10000.00'), availability='available', publication='published',
        )
        self.client.post(reverse('cart:add_to_cart', args=[painting.pk]))
        self.client.post(reverse('orders:place'), {
            'customer_name': 'Guest Buyer',
            'customer_phone': '0999123456',
            'customer_email': 'guest@example.com',
            'delivery_address': 'Area 10, Lilongwe, Malawi',
            'payment_method': 'cod',
        })
        order = Order.objects.get()
        self.assertEqual(order.delivery_charge, Decimal('5000.00'))
