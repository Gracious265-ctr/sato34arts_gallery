from django.conf import settings
from django.urls import path, include

urlpatterns = [
    path('studio/', include('staff.urls', namespace='staff')),
    path('', include('artworks.urls', namespace='artworks')),
    path('cart/', include('cart.urls', namespace='cart')),
    path('orders/', include('orders.urls', namespace='orders')),
    path('reviews/', include('reviews.urls', namespace='reviews')),
    path('system-audit/', include('system_audit.urls', namespace='system_audit')),
]

# Serve media files in development only
if settings.DEBUG:
    from django.conf.urls.static import static
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
