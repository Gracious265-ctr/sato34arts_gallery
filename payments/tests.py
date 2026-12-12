from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from artworks.models import Artwork, Category
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment, PaymentAttempt

User = get_user_model()


class CODConfirmationTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='admin1', email='admin1@example.com', password='pass12345', is_staff=True,
        )
        self.customer = User.objects.create_user(
            username='cust1', email='cust1@example.com', password='pass12345',
        )
        self.category = Category.objects.create(name='PayCat', slug='paycat')
        self.art = Artwork.objects.create(
            reference_code='SAT-8101', title='Pay Art', description='d', category=self.category,
            price=Decimal('20000.00'), availability='reserved', publication='published',
        )
        self.order = Order.objects.create(
            customer_name='Cust', customer_email='cust1@example.com', customer_phone='0999000000',
            total_price=Decimal('20000.00'), delivery_charge=Decimal('0.00'),
            payment_method='cod', status='pending',
        )
        self.order.items.create(
            artwork=self.art, artwork_title=self.art.title,
            artwork_reference=self.art.reference_code, quantity=1, price_snapshot=self.art.price,
        )
        self.payment = Payment.objects.create(
            order=self.order, method='cod', status='pending',
            amount=Decimal('20000.00'), currency='MWK',
        )
        Delivery.objects.create(order=self.order, delivery_address='Area 1, Lilongwe, Malawi', status='pending')

    def test_staff_must_confirm_exact_amount(self):
        self.client.force_login(self.staff)
        resp = self.client.post(reverse('staff:order_confirm_cod', args=[self.order.pk]),
                                {'received_amount': '19999.00'}, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.payment.refresh_from_db()
        self.art.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')
        self.assertEqual(self.art.availability, 'reserved')
        self.assertEqual(self.order.status, 'pending')

    def test_staff_confirm_cod_is_idempotent(self):
        self.client.force_login(self.staff)
        url = reverse('staff:order_confirm_cod', args=[self.order.pk])
        r1 = self.client.post(url, {'received_amount': '20000.00'}, follow=True)
        r2 = self.client.post(url, {'received_amount': '20000.00'}, follow=True)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.art.refresh_from_db()
        self.assertEqual(self.payment.status, 'paid')
        self.assertEqual(self.order.status, 'delivered')
        self.assertEqual(self.art.availability, 'sold')
        self.assertEqual(PaymentAttempt.objects.filter(payment=self.payment, status='succeeded').count(), 1)

    def test_non_admin_cannot_confirm_cod(self):
        self.client.force_login(self.customer)
        resp = self.client.post(reverse('staff:order_confirm_cod', args=[self.order.pk]),
                                {'received_amount': '20000.00'})
        self.assertEqual(resp.status_code, 404)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')
