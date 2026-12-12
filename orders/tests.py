from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from artworks.models import Artwork, Category
from cart.models import Cart, CartItem
from deliveries.models import Delivery, DeliveryStatusHistory
from orders.models import Order
from payments.models import Payment


User = get_user_model()


def make_artwork(reference='SAT-1001', title='Test Painting', price='150000.00'):
    category, _ = Category.objects.get_or_create(name='Paintings', slug='paintings')
    return Artwork.objects.create(
        reference_code=reference,
        title=title,
        description='A test artwork',
        category=category,
        price=Decimal(price),
        availability='available',
        publication='published',
    )


class GuestCheckoutTests(TestCase):
    def setUp(self):
        self.artwork = make_artwork()

    def test_anonymous_can_add_to_cart_checkout_and_track(self):
        resp = self.client.post(reverse('cart:add_to_cart', args=[self.artwork.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(CartItem.objects.count(), 1)

        resp = self.client.get(reverse('cart:checkout'))
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(reverse('orders:place'), {
            'customer_name': 'Guest One',
            'customer_phone': '0999123456',
            'customer_email': 'guest1@example.com',
            'payment_method': 'cod',
            'delivery_address': 'Area 10, Lilongwe, Malawi',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)

        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertIsNone(order.user)
        self.assertEqual(order.payment_method, 'cod')
        self.assertEqual(order.total_price, Decimal('150000.00'))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.customer_email, 'guest1@example.com')
        self.assertTrue(order.order_number.startswith('SATO-'))
        self.assertTrue(order.access_token)

        delivery = Delivery.objects.get(order=order)
        self.assertEqual(delivery.status, 'pending')
        self.assertIn('Lilongwe', delivery.delivery_address)

        payment = Payment.objects.get(order=order)
        self.assertEqual(payment.method, 'cod')
        self.assertEqual(payment.status, 'pending')

        self.artwork.refresh_from_db()
        self.assertEqual(self.artwork.availability, 'reserved')

        self.assertEqual(Cart.objects.count(), 0)
        self.assertIsNone(self.client.session.get('cart_id'))

        # Tokenized confirmation page still works for the guest.
        resp = self.client.get(reverse(
            'orders:order_track_detail',
            args=[order.order_number, order.access_token],
        ))
        self.assertEqual(resp.status_code, 200)

        # Track by phone and by email without any account.
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999123456'})
        self.assertContains(resp, order.order_number)
        resp = self.client.post(reverse('orders:order_track'), {'contact': 'guest1@example.com'})
        self.assertContains(resp, order.order_number)

    def test_header_cart_count_reflects_cart_contents(self):
        resp = self.client.get(reverse('artworks:gallery'))
        self.assertEqual(resp.context['cart_count'], 0)
        self.client.post(reverse('cart:add_to_cart', args=[self.artwork.pk]))
        resp = self.client.get(reverse('artworks:gallery'))
        self.assertEqual(resp.context['cart_count'], 1)

    def test_checkout_requires_address(self):
        self.client.post(reverse('cart:add_to_cart', args=[self.artwork.pk]))
        resp = self.client.post(reverse('orders:place'), {
            'customer_name': 'No Address',
            'customer_phone': '0999000000',
            'customer_email': 'no-address@example.com',
            'payment_method': 'cod',
            'delivery_address': '',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)


class RemovedCustomerAccountURLsTests(TestCase):
    """Every old customer account URL must now be a plain 404."""

    def test_old_account_pages_return_404(self):
        urls = [
            '/accounts/login/',
            '/accounts/register/',
            '/accounts/link-guest-orders/',
            '/accounts/addresses/',
            '/accounts/addresses/add/',
            '/accounts/addresses/1/edit/',
            '/accounts/addresses/1/delete/',
            '/accounts/addresses/1/set-default/',
            '/profile/login/',
            '/profile/register/',
            '/wishlist/',
            '/wishlist/toggle/1/',
            '/orders/list/',
            '/deliveries/list/',
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)


class PublicPagesHaveNoAccountLinksTests(TestCase):
    def setUp(self):
        self.artwork = make_artwork()

    def _public_urls(self):
        self.client.post(reverse('cart:add_to_cart', args=[self.artwork.pk]))
        return [
            reverse('artworks:gallery'),
            reverse('artworks:detail', args=[self.artwork.reference_code]),
            reverse('cart:cart_detail'),
            reverse('cart:checkout'),
            reverse('artworks:about'),
            reverse('artworks:contact'),
            reverse('orders:order_track'),
        ]

    def test_no_sign_in_register_login_or_logout_text(self):
        for url in self._public_urls():
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200)
                content = resp.content.decode().lower()
                for forbidden in ('sign in', 'register', 'login', 'logout'):
                    self.assertNotIn(forbidden, content)

    def test_checkout_has_no_account_fields(self):
        self.client.post(reverse('cart:add_to_cart', args=[self.artwork.pk]))
        resp = self.client.get(reverse('cart:checkout'))
        for field in ('create_account', 'password1', 'password2', 'address_id', 'save_address'):
            self.assertNotContains(resp, f'name="{field}"')

    def test_exactly_one_track_your_order_link_in_primary_nav(self):
        resp = self.client.get(reverse('artworks:gallery'))
        html = resp.content.decode()
        nav = html.split('aria-label="Primary"', 1)[1].split('</nav>', 1)[0]
        self.assertEqual(nav.count('Track Your Order'), 1)
        self.assertEqual(nav.count(reverse('orders:order_track')), 1)


class StaffOnlyAccessTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.staff = User.objects.create_user(
            username='staff1', email='staff1@example.com', password='pass12345', is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='cust1', email='cust1@example.com', password='pass12345', is_customer=True,
        )
        self.staff_urls = [
            reverse('staff:dashboard'),
            reverse('staff:painting_list'),
            reverse('staff:category_list'),
            reverse('staff:order_list'),
            reverse('staff:delivery_list'),
            reverse('staff:payment_list'),
            reverse('staff:reports'),
            reverse('staff:gallery_settings'),
            reverse('staff:audit_list'),
            reverse('staff:password_change'),
        ]

    def test_anonymous_gets_404_on_staff_urls(self):
        for url in self.staff_urls + [reverse('staff:staff_list')]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_non_staff_gets_404_on_staff_urls(self):
        self.client.force_login(self.customer)
        for url in self.staff_urls + [reverse('staff:staff_list')]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_staff_can_reach_staff_pages(self):
        self.client.force_login(self.staff)
        for url in self.staff_urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        # Staff accounts is superuser-only.
        self.assertEqual(self.client.get(reverse('staff:staff_list')).status_code, 404)


class StaffDeliveryAndPaymentTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='staff2', email='staff2@example.com', password='pass12345', is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='cust2', email='cust2@example.com', password='pass12345', is_customer=True,
        )
        self.order = Order.objects.create(
            customer_name='Guest Buyer', customer_email='buyer@example.com',
            customer_phone='0999111222', total_price=Decimal('10000.00'),
            delivery_charge=Decimal('500.00'), payment_method='cod',
        )
        self.delivery = Delivery.objects.create(
            order=self.order, delivery_address='Area 3, Mzuzu, Malawi', status='pending',
        )
        self.payment = Payment.objects.create(
            order=self.order, method='cod', status='pending',
            amount=self.order.total_with_delivery, currency='MWK', gateway='cod',
        )

    def test_staff_can_update_delivery_status(self):
        self.client.force_login(self.staff)
        resp = self.client.post(reverse('staff:order_delivery_status', args=[self.order.pk]), {
            'status': 'shipped',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'shipped')
        self.assertIsNotNone(self.delivery.shipped_at)
        self.assertTrue(DeliveryStatusHistory.objects.filter(
            delivery=self.delivery, new_status='shipped').exists())

    def test_non_staff_cannot_update_delivery(self):
        self.client.force_login(self.customer)
        resp = self.client.post(reverse('staff:order_delivery_status', args=[self.order.pk]), {
            'status': 'shipped',
        })
        self.assertEqual(resp.status_code, 404)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'pending')

    def test_anonymous_cannot_update_delivery(self):
        resp = self.client.post(reverse('staff:order_delivery_status', args=[self.order.pk]), {
            'status': 'shipped',
        })
        self.assertEqual(resp.status_code, 404)

    def test_staff_can_confirm_cod_payment(self):
        self.client.force_login(self.staff)
        resp = self.client.post(reverse('staff:order_confirm_cod', args=[self.order.pk]), {
            'received_amount': str(self.order.total_with_delivery),
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'paid')

    def test_anonymous_cannot_confirm_cod_payment(self):
        resp = self.client.post(reverse('staff:order_confirm_cod', args=[self.order.pk]), {
            'received_amount': str(self.order.total_with_delivery),
        })
        self.assertEqual(resp.status_code, 404)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')


class OrderAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner', email='owner@example.com', password='pass12345', is_customer=True,
        )
        self.order = Order.objects.create(
            user=self.owner, customer_name='Old Customer', customer_email='old@example.com',
            customer_phone='0999000000', total_price=Decimal('1000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )

    def test_legacy_owner_without_token_gets_404(self):
        self.client.force_login(self.owner)
        resp = self.client.get(reverse('orders:order_detail', args=[self.order.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_valid_token_grants_access(self):
        resp = self.client.get(
            reverse('orders:order_detail', args=[self.order.pk]) + f'?token={self.order.access_token}'
        )
        self.assertEqual(resp.status_code, 200)


class StudioLoginTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.staff = User.objects.create_user(
            username='staff3', email='staff3@example.com', password='pass12345', is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='cust3', email='cust3@example.com', password='pass12345', is_customer=True,
        )

    def test_non_staff_cannot_log_in(self):
        resp = self.client.post(reverse('staff:login'), {
            'email': 'cust3@example.com', 'password': 'pass12345',
        })
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(resp.status_code, 200)

    def test_staff_can_log_in(self):
        resp = self.client.post(reverse('staff:login'), {
            'email': 'staff3@example.com', 'password': 'pass12345',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)

    def test_inactive_staff_cannot_log_in(self):
        self.staff.is_active = False
        self.staff.save()
        resp = self.client.post(reverse('staff:login'), {
            'email': 'staff3@example.com', 'password': 'pass12345',
        })
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(resp.status_code, 200)


class StaffHeaderAndLogoutTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='staff5', email='staff5@example.com', password='pass12345', is_staff=True,
        )

    def test_login_url_points_at_studio_login(self):
        from django.conf import settings
        self.assertEqual(settings.LOGIN_URL, 'staff:login')

    def test_anonymous_header_has_no_studio_link(self):
        html = self.client.get(reverse('artworks:gallery')).content.decode()
        for label in ('Studio', 'Dashboard', 'Reports', 'Logout', 'Sign in'):
            self.assertNotIn(label, html)

    def test_staff_header_shows_studio_link(self):
        self.client.force_login(self.staff)
        html = self.client.get(reverse('artworks:gallery')).content.decode()
        self.assertIn('Studio', html)

    def test_staff_logout_requires_post_and_clears_session(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('staff:logout')).status_code, 405)

        resp = self.client.post(reverse('staff:logout'))
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)


class DeactivateCustomerAccountsCommandTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='staff4', email='staff4@example.com', password='pass12345', is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='cust4', email='cust4@example.com', password='pass12345', is_customer=True,
        )
        self.inactive_customer = User.objects.create_user(
            username='cust5', email='cust5@example.com', password='pass12345',
            is_customer=True, is_active=False,
        )

    def test_dry_run_changes_nothing(self):
        out = StringIO()
        call_command('deactivate_customer_accounts', '--dry-run', stdout=out)
        self.customer.refresh_from_db()
        self.staff.refresh_from_db()
        self.assertTrue(self.customer.is_active)
        self.assertTrue(self.staff.is_active)
        self.assertIn('dry-run', out.getvalue().lower())

    def test_real_run_deactivates_only_non_staff(self):
        call_command('deactivate_customer_accounts', stdout=StringIO())
        self.customer.refresh_from_db()
        self.staff.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.assertTrue(self.staff.is_active)
        # The account is kept, not deleted.
        self.assertTrue(User.objects.filter(pk=self.customer.pk).exists())
