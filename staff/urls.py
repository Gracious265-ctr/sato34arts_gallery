from django.urls import path

from .views import accounts, audit, auth, categories, dashboard, deliveries, orders, paintings, payments, reports, settings

app_name = 'staff'

urlpatterns = [
    path('login/', auth.login_view, name='login'),
    path('logout/', auth.logout_view, name='logout'),
    path('password/', auth.password_change, name='password_change'),
    path('', dashboard.dashboard, name='dashboard'),

    path('paintings/', paintings.painting_list, name='painting_list'),
    path('paintings/new/', paintings.painting_create, name='painting_create'),
    path('paintings/<int:pk>/edit/', paintings.painting_edit, name='painting_edit'),
    path('paintings/<int:pk>/action/<str:action>/', paintings.painting_action, name='painting_action'),
    path('paintings/<int:pk>/delete/', paintings.painting_delete, name='painting_delete'),

    path('categories/', categories.category_list, name='category_list'),
    path('categories/new/', categories.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', categories.category_edit, name='category_edit'),
    path('categories/<int:pk>/toggle/', categories.category_toggle, name='category_toggle'),
    path('categories/<int:pk>/delete/', categories.category_delete, name='category_delete'),

    path('orders/', orders.order_list, name='order_list'),
    path('orders/<int:pk>/', orders.order_detail, name='order_detail'),
    path('orders/<int:pk>/delivery/', orders.order_delivery_status, name='order_delivery_status'),
    path('orders/<int:pk>/confirm-cod/', orders.order_confirm_cod, name='order_confirm_cod'),
    path('orders/<int:pk>/cancel/', orders.order_cancel, name='order_cancel'),
    path('orders/<int:pk>/note/', orders.order_note, name='order_note'),

    path('deliveries/', deliveries.delivery_list, name='delivery_list'),
    path('deliveries/<int:order_pk>/status/', deliveries.delivery_status, name='delivery_status'),

    path('payments/', payments.payment_list, name='payment_list'),

    path('reports/', reports.report_index, name='reports'),
    path('reports/export.csv', reports.report_export, name='report_export'),

    path('settings/', settings.gallery_settings, name='gallery_settings'),
    path('audit/', audit.audit_list, name='audit_list'),

    path('staff/', accounts.staff_list, name='staff_list'),
    path('staff/create/', accounts.staff_create, name='staff_create'),
    path('staff/<int:pk>/toggle/', accounts.staff_toggle, name='staff_toggle'),
    path('staff/<int:pk>/password/', accounts.staff_password, name='staff_password'),
]
