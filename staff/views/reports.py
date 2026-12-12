import csv
from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import render

from payments.models import Payment
from payments.services import cod_ledger, cod_summary
from staff.decorators import staff_required
from staff.forms import ReportFilterForm


def _filtered(request):
    form = ReportFilterForm(request.GET or None)
    if form.is_bound and not form.is_valid():
        return form, None
    data = form.cleaned_data if form.is_bound else {}
    return form, cod_ledger(
        start=data.get('start_date'), end=data.get('end_date'),
        status=data.get('status') or '',
    )


@staff_required
def report_index(request):
    form, ledger = _filtered(request)
    context = {'form': form, 'ledger': None, 'summary': cod_summary()}
    if ledger is not None:
        summary = cod_summary(ledger)
        confirmed = ledger.filter(status='paid').exclude(order__status__in=['cancelled', 'refunded'])
        order_totals = confirmed.aggregate(
            artwork_sales=Sum('order__total_price'),
            delivery_charges=Sum('order__delivery_charge'),
            order_count=Count('order', distinct=True),
        )
        context.update({
            'ledger': ledger.select_related('order').order_by('-created_at')[:200],
            'summary': summary,
            'order_totals': order_totals,
            'payments_by_status': ledger.values('status').annotate(
                total=Sum('amount'), count=Count('id')).order_by('status'),
            'outstanding_cod': summary['outstanding'],
            'net_received': summary['net'],
        })
    return render(request, 'staff/reports/index.html', context)


def _csv_cell(value):
    """Escape a CSV cell and neutralise spreadsheet formula injection."""
    text = '' if value is None else str(value)
    if text.startswith(('=', '+', '-', '@')):
        text = "'" + text
    return text


@staff_required
def report_export(request):
    form, ledger = _filtered(request)
    if ledger is None or not form.is_valid():
        messages.error(request, 'Fix the report filters before exporting.')
        return report_index(request)

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="cod-ledger.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Date', 'Order number', 'Customer', 'Email', 'Payment status',
        'Method', 'Amount', 'Fee', 'Refund', 'Net', 'Order total', 'Delivery charge',
    ])
    for payment in ledger.select_related('order').order_by('-created_at'):
        order = payment.order
        writer.writerow([
            _csv_cell(payment.created_at.strftime('%Y-%m-%d %H:%M')),
            _csv_cell(order.order_number),
            _csv_cell(order.customer_name),
            _csv_cell(order.customer_email),
            _csv_cell(payment.status),
            _csv_cell(payment.method),
            _csv_cell(payment.amount),
            _csv_cell(payment.fee_amount),
            _csv_cell(payment.refund_amount),
            _csv_cell(payment.net_amount),
            _csv_cell(order.total_with_delivery),
            _csv_cell(order.delivery_charge),
        ])
    return response
