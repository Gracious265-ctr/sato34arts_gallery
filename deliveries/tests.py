from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from artworks.models import Artwork, Category
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment

User = get_user_model()


class DeliveryTransitionTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username='admin2', email='admin2@example.com', password='pass12345', is_staff=True,
        )
        self.category = Category.objects.create(name='DelCat', slug='delcat')
        self.art = Artwork.objects.create(
            reference_code='SAT-8201', title='Del Art', description='d', category=self.category,
            price=Decimal('20000.00'), availability='reserved', publication='published',
        )
        self.order = Order.objects.create(
            customer_name='Cust', customer_email='cust2@example.com', customer_phone='0999000000',
            total_price=Decimal('20000.00'), delivery_charge=Decimal('0.00'),
            payment_method='cod', status='pending',
        )
        self.order.items.create(
            artwork=self.art, artwork_title=self.art.title,
            artwork_reference=self.art.reference_code, quantity=1, price_snapshot=self.art.price,
        )
        Payment.objects.create(order=self.order, method='cod', status='pending',
                               amount=Decimal('20000.00'), currency='MWK')
        Delivery.objects.create(order=self.order, delivery_address='Area 1, Lilongwe, Malawi', status='pending')

    def _post(self, status):
        return self.client.post(reverse('staff:delivery_status', args=[self.order.pk]), {'status': status})

    def test_invalid_transition_rejected(self):
        self.client.force_login(self.staff)
        self._post('delivered')
        delivery = Delivery.objects.get(order=self.order)
        self.assertEqual(delivery.status, 'pending')

    def test_delivered_does_not_mark_cod_paid(self):
        self.client.force_login(self.staff)
        self._post('processing')
        self._post('shipped')
        self._post('delivered')
        payment = Payment.objects.get(order=self.order)
        delivery = Delivery.objects.get(order=self.order)
        self.art.refresh_from_db()
        self.assertEqual(delivery.status, 'delivered')
        self.assertEqual(payment.status, 'pending')
        self.assertEqual(self.art.availability, 'reserved')
