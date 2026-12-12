from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from deliveries.models import Delivery
from orders.models import Order


class OrderTrackingTests(TestCase):
    """Public phone/email order tracking, rate limiting, and privacy."""

    def setUp(self):
        # Rate limiting uses the shared cache; reset it so tests are independent.
        cache.clear()

    def test_track_by_phone_only(self):
        order = Order.objects.create(
            customer_name='Phone Tester', customer_email='phone@test.com',
            customer_phone='0999123456', total_price=Decimal('20000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999123456'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, order.order_number)

    def test_track_by_email_only(self):
        order = Order.objects.create(
            customer_name='Email Tester', customer_email='email@test.com',
            customer_phone='0999000000', total_price=Decimal('15000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        resp = self.client.post(reverse('orders:order_track'), {'contact': 'email@test.com'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, order.order_number)

    def test_track_no_contact_submitted(self):
        resp = self.client.post(reverse('orders:order_track'), {'contact': ''}, follow=True)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode().lower()
        self.assertIn('enter the phone number or email', content)

    def test_track_formatted_phone_normalization(self):
        order = Order.objects.create(
            customer_name='Format Tester', customer_email='fmt@test.com',
            customer_phone='+265999123456', total_price=Decimal('20000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        # Local Malawi format should normalize to the same canonical number.
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999123456'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, order.order_number)

    def test_track_multiple_orders_one_contact(self):
        order1 = Order.objects.create(
            customer_name='Multi 1', customer_email='multi@test.com',
            customer_phone='0999111222', total_price=Decimal('10000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        order2 = Order.objects.create(
            customer_name='Multi 2', customer_email='multi@test.com',
            customer_phone='0999000000', total_price=Decimal('15000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        resp = self.client.post(reverse('orders:order_track'), {'contact': 'multi@test.com'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, order1.order_number)
        self.assertContains(resp, order2.order_number)

    def test_track_no_match_generic_response(self):
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999888777'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode().lower()
        self.assertIn('could not find an order', content)
        for leaked in ('phone number is incorrect', 'order number is incorrect',
                       'no order found for this phone', 'wrong phone'):
            self.assertNotIn(leaked, content)

    def test_track_rate_limiting(self):
        for _ in range(10):
            resp = self.client.post(reverse('orders:order_track'), {'contact': '0999888777'})
            self.assertEqual(resp.status_code, 200)
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999888777'})
        self.assertEqual(resp.status_code, 429)

    def test_track_no_sensitive_address_disclosure(self):
        order = Order.objects.create(
            customer_name='Privacy Test', customer_email='privacy@test.com',
            customer_phone='0999123456', total_price=Decimal('20000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        Delivery.objects.create(
            order=order, delivery_address='Area 25, Lilongwe, Malawi', status='pending',
        )
        resp = self.client.post(reverse('orders:order_track'), {'contact': '0999123456'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        content = resp.content.decode().lower()
        self.assertIn('order(s) found', content)
        # Inspect only the results block: the form may echo the submitted contact.
        results_html = content.split('order(s) found', 1)[1]
        self.assertNotIn('area 25', results_html)
        self.assertNotIn('privacy@test.com', results_html)
        self.assertNotIn('0999123456', results_html)
        self.assertIn('status', results_html)
