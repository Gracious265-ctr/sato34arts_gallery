from django.db import models
from django.contrib.auth import get_user_model
from orders.models import Order

User = get_user_model()


class Delivery(models.Model):
    """
    Delivery record linked to an order.
    Tracks delivery status and tracking information.
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('exception', 'Delivery Exception'),
        ('cancelled', 'Cancelled'),
    ]

    ORDER_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='delivery',
        verbose_name='order'
    )
    delivery_address = models.TextField(verbose_name='delivery address')
    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default='pending'
    )
    tracking_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='tracking number'
    )
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'delivery'
        verbose_name_plural = 'deliveries'

    def __str__(self):
        return f"Delivery for Order {self.order.pk} - {self.status}"

    @property
    def is_complete(self):
        """Check if delivery is complete (delivered or cancelled)."""
        return self.status in ['delivered', 'cancelled']

    @property
    def is_shipped(self):
        """Check if order has been shipped."""
        return self.status in ['shipped', 'out_for_delivery', 'delivered']

    @property
    def days_in_transit(self):
        """Calculate days since shipment (if shipped)."""
        if self.shipped_at:
            from django.utils import timezone
            return (timezone.now().date() - self.shipped_at.date()).days
        return None

    @property
    def short_address(self):
        """Area/city only, for queue rows that must not expose full addresses."""
        parts = [p.strip() for p in (self.delivery_address or '').split(',') if p.strip()]
        return ', '.join(parts[:2]) or '—'


class DeliveryStatusHistory(models.Model):
    """
    Historical record of delivery status changes.
    Enables tracking of when status changed and why.
    """
    delivery = models.ForeignKey(
        Delivery,
        on_delete=models.CASCADE,
        related_name='status_history',
        verbose_name='delivery'
    )
    previous_status = models.CharField(max_length=25, verbose_name='previous status')
    new_status = models.CharField(max_length=25, verbose_name='new status')
    changed_at = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='changed by'
    )
    notes = models.TextField(blank=True, verbose_name='notes')

    class Meta:
        verbose_name = 'delivery status history'
        verbose_name_plural = 'delivery status history'
        ordering = ['-changed_at']

    def __str__(self):
        return f"Order {self.delivery.order.pk}: {self.previous_status} → {self.new_status} at {self.changed_at}"