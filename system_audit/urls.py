from django.urls import path
from . import views

app_name = 'system_audit'

urlpatterns = [
    path('admin/logs/', views.audit_log_list, name='audit_log_list'),
]