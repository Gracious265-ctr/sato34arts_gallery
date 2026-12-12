from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('place/', views.order_place, name='place'),
    path('track/', views.order_track_lookup, name='order_track'),
    path('track/<str:order_number>/<str:token>/', views.order_track_detail, name='order_track_detail'),
    path('detail/<int:order_pk>/', views.order_detail, name='order_detail'),
    # Legacy staff URLs: 301 to the studio for admins, 404 for everyone else.
    path('list/', views.legacy_order_list, name='order_list'),
    path('admin/dashboard/', views.legacy_dashboard, name='admin_dashboard'),
    path('admin/financial-report/', views.legacy_financial_report, name='admin_financial_report'),
]
