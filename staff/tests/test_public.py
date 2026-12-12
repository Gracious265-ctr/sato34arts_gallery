from decimal import Decimal

from django.urls import reverse

from artworks.models import Artwork, Category

from .base import StaffTestBase


class PublicSiteAccountHidingTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name='Public', slug='public')
        self.painting = Artwork.objects.create(
            title='Public Painting', description='Visible work', category=self.category,
            price=Decimal('1000.00'), availability='available', publication='published',
        )
        self.client.post(reverse('cart:add_to_cart', args=[self.painting.pk]))

    def _urls(self):
        return [
            reverse('artworks:gallery'),
            reverse('artworks:detail', args=[self.painting.reference_code]),
            reverse('cart:cart_detail'),
            reverse('cart:checkout'),
            reverse('orders:order_track'),
            reverse('artworks:about'),
            reverse('artworks:contact'),
        ]

    def test_anonymous_never_sees_account_or_studio_links(self):
        for url in self._urls():
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                content = resp.content.decode().lower()
                for forbidden in ('sign in', 'register', 'login', 'logout', 'admin', '/studio/'):
                    self.assertNotIn(forbidden, content)

    def test_logged_in_admin_sees_studio_link(self):
        self.client.force_login(self.staff)
        content = self.client.get(reverse('artworks:gallery')).content.decode()
        self.assertIn('Studio', content)
        self.assertIn(reverse('staff:dashboard'), content)
