import csv
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from orders.models import Order
from payments.models import Payment

from .base import StaffTestBase


class ReportStudioTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.start = today.isoformat()
        self.end = today.isoformat()
        self.paid_order = Order.objects.create(
            customer_name='=SUM(A1:A2)', customer_email='paid@example.com',
            customer_phone='0999000000', total_price=Decimal('1000.00'),
            delivery_charge=Decimal('200.00'), payment_method='cod', status='delivered',
        )
        self.paid = Payment.objects.create(
            order=self.paid_order, method='cod', status='paid',
            amount=Decimal('1200.00'), currency='MWK',
            fee_amount=Decimal('20.00'), refund_amount=Decimal('5.00'),
        )
        self.pending_order = Order.objects.create(
            customer_name='Pending Person', customer_email='pending@example.com',
            customer_phone='0888000000', total_price=Decimal('800.00'),
            delivery_charge=Decimal('0.00'), payment_method='cod', status='pending',
        )
        self.pending = Payment.objects.create(
            order=self.pending_order, method='cod', status='pending',
            amount=Decimal('800.00'), currency='MWK',
        )
        self.login_staff()

    def test_report_totals_reconcile_with_payments_page(self):
        params = {'start_date': self.start, 'end_date': self.end}
        report = self.client.get(reverse('staff:reports'), params)
        ledger = self.client.get(reverse('staff:payment_list'), params)
        self.assertEqual(report.context['summary']['paid'], ledger.context['summary']['paid'])
        self.assertEqual(report.context['summary']['outstanding'], ledger.context['summary']['outstanding'])
        self.assertEqual(report.context['summary']['net'], ledger.context['summary']['net'])
        self.assertEqual(report.context['summary']['paid'], Decimal('1200.00'))
        self.assertEqual(report.context['summary']['outstanding'], Decimal('800.00'))
        self.assertEqual(report.context['summary']['net'], Decimal('1175.00'))
        self.assertEqual(report.context['order_totals']['artwork_sales'], Decimal('1000.00'))
        self.assertEqual(report.context['order_totals']['delivery_charges'], Decimal('200.00'))

    def test_csv_headers_content_and_formula_injection(self):
        resp = self.client.get(reverse('staff:report_export'), {
            'start_date': self.start, 'end_date': self.end,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn('text/csv', resp['Content-Type'])
        rows = list(csv.reader(resp.content.decode().splitlines()))
        self.assertEqual(rows[0][0], 'Date')
        self.assertIn('Order number', rows[0])
        paid_row = next(row for row in rows[1:] if row[1] == self.paid_order.order_number)
        # Formula injection neutralised with a leading apostrophe.
        self.assertEqual(paid_row[2], "'=SUM(A1:A2)")
        self.assertEqual(paid_row[4], 'paid')

    def test_invalid_dates_show_form_error(self):
        resp = self.client.get(reverse('staff:reports'), {'start_date': 'not-a-date'})
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.context['ledger'])
        self.assertContains(resp, 'Enter a valid date')

    def test_csv_refuses_invalid_filters(self):
        resp = self.client.get(reverse('staff:report_export'), {'start_date': 'not-a-date'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Enter a valid date')
