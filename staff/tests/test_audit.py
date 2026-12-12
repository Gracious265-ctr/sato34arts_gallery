from decimal import Decimal

from django.test import Client
from django.urls import reverse

from artworks.models import Artwork, Category
from deliveries.models import Delivery
from orders.models import Order
from payments.models import Payment
from system_audit.models import AuditLog

from .base import StaffTestBase


class AuditStudioTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name='Audit', slug='audit')
        self.painting = Artwork.objects.create(
            title='Audit Painting', description='d', category=self.category,
            price=Decimal('1000.00'), availability='reserved', publication='published',
        )
        self.order = Order.objects.create(
            customer_name='Guest', customer_email='guest@example.com',
            customer_phone='0999000000', total_price=Decimal('1000.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        self.order.items.create(
            artwork=self.painting, artwork_title=self.painting.title,
            artwork_reference=self.painting.reference_code, quantity=1,
            price_snapshot=self.painting.price,
        )
        self.delivery = Delivery.objects.create(order=self.order, delivery_address='Area 1', status='pending')
        self.payment = Payment.objects.create(
            order=self.order, method='cod', status='pending', amount=Decimal('1000.00'),
        )
        self.login_staff(self.superuser)

    def _assert_one_new(self, action, before):
        self.assertEqual(AuditLog.objects.filter(action=action).count(), before + 1)

    def test_each_staff_mutation_writes_exactly_one_audit_entry(self):
        draft = Artwork.objects.create(
            title='Draft Painting', description='d', category=self.category,
            price=Decimal('500.00'), availability='available', publication='draft',
        )
        before = AuditLog.objects.filter(action='painting_published').count()
        self.client.post(reverse('staff:painting_action', args=[draft.pk, 'publish']))
        self._assert_one_new('painting_published', before)

        before = AuditLog.objects.filter(action='category_changed').count()
        self.client.post(reverse('staff:category_toggle', args=[self.category.pk]))
        self._assert_one_new('category_changed', before)

        before = AuditLog.objects.filter(action='order_note').count()
        self.client.post(reverse('staff:order_note', args=[self.order.pk]), {'note': 'Internal note'})
        self._assert_one_new('order_note', before)

        before = AuditLog.objects.filter(action='delivery_status').count()
        self.client.post(reverse('staff:order_delivery_status', args=[self.order.pk]), {'status': 'processing'})
        self._assert_one_new('delivery_status', before)

        before = AuditLog.objects.filter(action='payment_status').count()
        self.client.post(reverse('staff:order_confirm_cod', args=[self.order.pk]),
                         {'received_amount': '1000.00'})
        self._assert_one_new('payment_status', before)

        before = AuditLog.objects.filter(action='settings_changed').count()
        self.client.post(reverse('staff:gallery_settings'), {'default_delivery_charge': '100.00'})
        self._assert_one_new('settings_changed', before)

        before = AuditLog.objects.filter(action='staff_account_changed').count()
        self.client.post(reverse('staff:staff_create'), {
            'email': 'newstaff@example.com',
            'first_name': 'New', 'last_name': 'Staff',
            'password1': 'A-strong-pass-42', 'password2': 'A-strong-pass-42',
        })
        self._assert_one_new('staff_account_changed', before)

    def test_authentication_events_are_logged_without_passwords(self):
        client = Client()
        client.post(reverse('staff:login'), {'email': 'staff@example.com', 'password': 'wrong-pass'})
        client.post(reverse('staff:login'), {'email': 'staff@example.com', 'password': 'pass12345'})
        client.post(reverse('staff:logout'))

        actions = set(AuditLog.objects.values_list('action', flat=True))
        self.assertIn('staff_login_failed', actions)
        self.assertIn('staff_login', actions)
        self.assertIn('staff_logout', actions)

        for log in AuditLog.objects.all():
            blob = ' '.join([
                log.object_repr, log.old_value, log.new_value, log.changed_field,
            ])
            self.assertNotIn('pass12345', blob)
            self.assertNotIn('wrong-pass', blob)

    def test_password_change_is_audited(self):
        self.client.post(reverse('staff:password_change'), {
            'old_password': 'pass12345',
            'new_password1': 'A-new-strong-pass-42',
            'new_password2': 'A-new-strong-pass-42',
        })
        self.assertEqual(AuditLog.objects.filter(action='staff_password_changed').count(), 1)
