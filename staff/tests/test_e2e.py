from decimal import Decimal

from django.test import Client
from django.urls import reverse

from artworks.models import Artwork, Category
from orders.models import Order
from payments.models import Payment

from .base import StaffTestBase, make_image


class EndToEndStudioFlowTests(StaffTestBase):
    def test_painting_checkout_cod_delivery_report(self):
        self.login_staff()
        category = Category.objects.create(name='EndToEnd', slug='end-to-end')

        resp = self.client.post(reverse('staff:painting_create'), {
            'title': 'End to End Painting',
            'description': 'A complete flow.',
            'category': str(category.pk),
            'price': '150000.00',
            'medium': 'Oil',
            'dimensions': '50 x 70 cm',
            'year_created': '2025',
            'primary_photo': make_image('e2e.jpg'),
            'images-TOTAL_FORMS': '0',
            'images-INITIAL_FORMS': '0',
            'images-MIN_NUM_FORMS': '0',
            'images-MAX_NUM_FORMS': '1000',
        })
        self.assertEqual(resp.status_code, 302)
        painting = Artwork.objects.get(title='End to End Painting')

        self.client.post(reverse('staff:painting_action', args=[painting.pk, 'publish']))
        painting.refresh_from_db()
        self.assertEqual(painting.publication, 'published')

        guest = Client()
        guest.post(reverse('cart:add_to_cart', args=[painting.pk]))
        self.assertEqual(guest.get(reverse('cart:checkout')).status_code, 200)
        resp = guest.post(reverse('orders:place'), {
            'customer_name': 'Guest Collector',
            'customer_phone': '0999123456',
            'customer_email': 'collector@example.com',
            'delivery_address': 'Area 10, Lilongwe, Malawi',
            'payment_method': 'cod',
        })
        self.assertEqual(resp.status_code, 302)
        order = Order.objects.get()
        self.assertIsNone(order.user)
        painting.refresh_from_db()
        self.assertEqual(painting.availability, 'reserved')

        self.client.post(reverse('staff:order_delivery_status', args=[order.pk]), {'status': 'processing'})
        self.client.post(reverse('staff:order_delivery_status', args=[order.pk]), {'status': 'shipped'})

        self.client.post(reverse('staff:order_confirm_cod', args=[order.pk]), {
            'received_amount': str(order.total_with_delivery),
        })
        payment = Payment.objects.get(order=order)
        order.refresh_from_db()
        painting.refresh_from_db()
        self.assertEqual(payment.status, 'paid')
        self.assertEqual(order.status, 'delivered')
        self.assertEqual(painting.availability, 'sold')

        report = self.client.get(reverse('staff:reports'))
        self.assertContains(report, order.order_number)

        csv_response = self.client.get(reverse('staff:report_export'))
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn(order.order_number, csv_response.content.decode())
