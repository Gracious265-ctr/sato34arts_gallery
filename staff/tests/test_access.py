from decimal import Decimal

from django.urls import reverse

from artworks.models import Artwork, Category
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment

from .base import StaffTestBase


class StudioAccessTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name='Access', slug='access')
        self.painting = Artwork.objects.create(
            title='Access Painting', description='d', category=self.category,
            price=Decimal('1000.00'), availability='available', publication='published',
        )
        self.order = Order.objects.create(
            customer_name='Guest', customer_email='guest@example.com',
            customer_phone='0999000000', total_price=Decimal('1000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        Delivery.objects.create(order=self.order, delivery_address='Area 1, Lilongwe', status='pending')
        Payment.objects.create(order=self.order, method='cod', status='pending',
                               amount=Decimal('1000.00'), currency='MWK')

    def read_urls(self):
        return [
            reverse('staff:dashboard'),
            reverse('staff:painting_list'),
            reverse('staff:painting_create'),
            reverse('staff:painting_edit', args=[self.painting.pk]),
            reverse('staff:category_list'),
            reverse('staff:category_create'),
            reverse('staff:category_edit', args=[self.category.pk]),
            reverse('staff:order_list'),
            reverse('staff:order_detail', args=[self.order.pk]),
            reverse('staff:delivery_list'),
            reverse('staff:payment_list'),
            reverse('staff:reports'),
            reverse('staff:gallery_settings'),
            reverse('staff:audit_list'),
            reverse('staff:password_change'),
        ]

    def superuser_read_urls(self):
        return [
            reverse('staff:staff_list'),
            reverse('staff:staff_password', args=[self.staff.pk]),
        ]

    def mutation_urls(self):
        return [
            reverse('staff:painting_action', args=[self.painting.pk, 'publish']),
            reverse('staff:painting_delete', args=[self.painting.pk]),
            reverse('staff:category_toggle', args=[self.category.pk]),
            reverse('staff:category_delete', args=[self.category.pk]),
            reverse('staff:order_delivery_status', args=[self.order.pk]),
            reverse('staff:order_confirm_cod', args=[self.order.pk]),
            reverse('staff:order_cancel', args=[self.order.pk]),
            reverse('staff:order_note', args=[self.order.pk]),
            reverse('staff:delivery_status', args=[self.order.pk]),
            reverse('staff:staff_create'),
            reverse('staff:staff_toggle', args=[self.staff.pk]),
            reverse('staff:logout'),
        ]

    def test_login_page_is_public(self):
        self.assertEqual(self.client.get(reverse('staff:login')).status_code, 200)

    def test_anonymous_gets_404_everywhere_else(self):
        for url in self.read_urls() + self.superuser_read_urls() + self.mutation_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_non_staff_gets_404_everywhere(self):
        self.client.force_login(self.customer)
        for url in self.read_urls() + self.superuser_read_urls() + self.mutation_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_admin_gets_200_on_read_pages(self):
        self.login_staff(self.superuser)
        for url in self.read_urls() + self.superuser_read_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_mutating_urls_reject_get_for_admin(self):
        self.login_staff(self.superuser)
        for url in self.mutation_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_staff_accounts_page_is_superuser_only(self):
        self.login_staff(self.staff)
        self.assertEqual(self.client.get(reverse('staff:staff_list')).status_code, 404)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(reverse('staff:staff_list')).status_code, 200)

    def test_superuser_cannot_deactivate_self(self):
        self.client.force_login(self.superuser)
        self.client.post(reverse('staff:staff_toggle', args=[self.superuser.pk]))
        self.superuser.refresh_from_db()
        self.assertTrue(self.superuser.is_active)

    def test_staff_session_hardening(self):
        from django.conf import settings
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, 'Lax')
        self.assertEqual(settings.STAFF_SESSION_IDLE_TIMEOUT, 7200)
        self.login_staff()
        self.client.get(reverse('staff:dashboard'))
        self.assertLessEqual(self.client.session.get_expiry_age(), 7200)

    def test_deactivated_staff_cannot_log_in(self):
        self.staff.is_active = False
        self.staff.save()
        resp = self.client.post(reverse('staff:login'), {
            'email': 'staff@example.com', 'password': 'pass12345',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
