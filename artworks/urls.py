from django.urls import path
from . import views

app_name = 'artworks'

urlpatterns = [
    path('', views.gallery, name='gallery'),
    path('artwork/<str:reference_code>/', views.artwork_detail, name='detail'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
]
