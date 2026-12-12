from django.core.paginator import Paginator
from django.shortcuts import render

from payments.services import cod_ledger, cod_summary
from staff.decorators import staff_required
from staff.forms import ReportFilterForm


@staff_required
def payment_list(request):
    form = ReportFilterForm(request.GET or None)
    payments = None
    summary = cod_summary()
    page_obj = None
    if not form.is_bound or form.is_valid():
        data = form.cleaned_data if form.is_bound else {}
        q = (request.GET.get('q') or '').strip()
        payments_qs = cod_ledger(
            start=data.get('start_date'), end=data.get('end_date'),
            status=data.get('status') or '', query=q,
        )
        summary = cod_summary(payments_qs)
        page_obj = Paginator(payments_qs.order_by('-created_at'), 20).get_page(request.GET.get('page'))
        payments = page_obj.object_list
    return render(request, 'staff/payments/list.html', {
        'form': form,
        'page_obj': page_obj,
        'payments': payments,
        'summary': summary,
        'q': (request.GET.get('q') or '').strip(),
    })
