from decimal import Decimal

from django.urls import NoReverseMatch, reverse

from artworks.models import Artwork, Category
from deliveries.models import Delivery, DeliveryStatusHistory
from orders.models import Order, OrderItem
from payments.models import Payment, PaymentAttempt
from system_audit.models import AuditLog

from .base import StaffTestBase


class OrderStudioTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name='Orders', slug='orders')
        self.painting = Artwork.objects.create(
            title='Order Painting', description='d', category=self.category,
            price=Decimal('1000.00'), availability='reserved', publication='published',
        )
        self.order = Order.objects.create(
            customer_name='Guest Buyer', customer_email='buyer@example.com',
            customer_phone='0999111222', total_price=Decimal('1000.00'),
            delivery_charge=Decimal('200.00'), payment_method='cod', status='pending',
        )
        OrderItem.objects.create(
            order=self.order, artwork=self.painting, artwork_title=self.painting.title,
            artwork_reference=self.painting.reference_code, quantity=1,
            price_snapshot=self.painting.price,
        )
        self.delivery = Delivery.objects.create(
            order=self.order, delivery_address='Area 25, Lilongwe, Malawi', status='pending',
        )
        self.payment = Payment.objects.create(
            order=self.order, method='cod', status='pending',
            amount=self.order.total_with_delivery, currency='MWK',
        )
        self.login_staff()

    def test_order_search_and_filters(self):
        other = Order.objects.create(
            customer_name='Second Person', customer_email='second@example.com',
            customer_phone='0888000000', total_price=Decimal('50.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod', status='delivered',
        )
        Payment.objects.create(order=other, method='cod', status='paid', amount=Decimal('50.00'))
        Delivery.objects.create(order=other, delivery_address='Area 1, Blantyre', status='delivered')

        resp = self.client.get(reverse('staff:order_list'), {'q': 'Second'})
        self.assertEqual([o.pk for o in resp.context['orders']], [other.pk])

        resp = self.client.get(reverse('staff:order_list'), {'q': 'Order Painting'})
        self.assertEqual([o.pk for o in resp.context['orders']], [self.order.pk])

        resp = self.client.get(reverse('staff:order_list'), {'order_status': 'delivered'})
        self.assertEqual([o.pk for o in resp.context['orders']], [other.pk])

        resp = self.client.get(reverse('staff:order_list'), {'payment_status': 'pending'})
        self.assertEqual([o.pk for o in resp.context['orders']], [self.order.pk])

        resp = self.client.get(reverse('staff:order_list'), {'delivery_status': 'delivered'})
        self.assertEqual([o.pk for o in resp.context['orders']], [other.pk])

        resp = self.client.get(reverse('staff:order_list'), {'sort': 'total_high'})
        self.assertEqual(resp.context['orders'][0].pk, self.order.pk)

    def test_cancel_releases_reservation_and_writes_audit(self):
        resp = self.client.post(reverse('staff:order_cancel', args=[self.order.pk]), {
            'reason': 'Customer changed their mind',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.painting.refresh_from_db()
        self.payment.refresh_from_db()
        self.delivery.refresh_from_db()
        self.assertEqual(self.order.status, 'cancelled')
        self.assertEqual(self.painting.availability, 'available')
        self.assertEqual(self.payment.status, 'cancelled')
        self.assertEqual(self.delivery.status, 'cancelled')
        self.assertEqual(AuditLog.objects.filter(action='order_cancelled').count(), 1)

    def test_cancel_blocked_after_shipping(self):
        self.delivery.status = 'shipped'
        self.delivery.save()
        self.client.post(reverse('staff:order_cancel', args=[self.order.pk]), {'reason': 'Too late now'})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'pending')

    def test_delivery_transition_rules(self):
        url = reverse('staff:order_delivery_status', args=[self.order.pk])
        self.client.post(url, {'status': 'delivered'})
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, 'pending')

        self.client.post(url, {'status': 'processing'})
        self.delivery.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.delivery.status, 'processing')
        self.assertEqual(self.order.status, 'processing')
        self.assertTrue(DeliveryStatusHistory.objects.filter(delivery=self.delivery).exists())

    def test_cod_exact_amount_and_idempotent(self):
        url = reverse('staff:order_confirm_cod', args=[self.order.pk])
        self.client.post(url, {'received_amount': '1199.00'})
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')

        self.client.post(url, {'received_amount': '1200.00'})
        self.client.post(url, {'received_amount': '1200.00'})
        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.painting.refresh_from_db()
        self.delivery.refresh_from_db()
        self.assertEqual(self.payment.status, 'paid')
        self.assertEqual(self.order.status, 'delivered')
        self.assertEqual(self.painting.availability, 'sold')
        self.assertEqual(self.delivery.status, 'delivered')
        self.assertEqual(PaymentAttempt.objects.filter(payment=self.payment, status='succeeded').count(), 1)
        self.assertEqual(AuditLog.objects.filter(action='payment_status').count(), 1)

    def test_internal_note_is_audited_and_shown(self):
        self.client.post(reverse('staff:order_note', args=[self.order.pk]), {'note': 'Call before delivery'})
        entry = AuditLog.objects.get(action='order_note')
        self.assertEqual(entry.new_value, 'Call before delivery')
        resp = self.client.get(reverse('staff:order_detail', args=[self.order.pk]))
        self.assertContains(resp, 'Call before delivery')

    def test_online_payment_urls_do_not_resolve(self):
        for name in ('start_online', 'verify_online', 'payment_detail', 'confirm_cod', 'payment_retry'):
            with self.subTest(name=name):
                with self.assertRaises(NoReverseMatch):
                    reverse(f'payments:{name}', args=[1])
        self.assertEqual(list(dict(Payment.METHOD_CHOICES).keys()), ['cod'])
