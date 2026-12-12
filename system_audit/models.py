from django.db import models

# Create your models here.
from django.db import models


class AuditLog(models.Model):
    """
    Audit log for tracking order, payment, and delivery status changes.
    """
    ACTION_CHOICES = [
        ('order_status', 'Order Status Changed'),
        ('payment_status', 'Payment Status Changed'),
        ('payment_fee', 'Payment Fee Updated'),
        ('payment_refund', 'Payment Refunded'),
        ('delivery_status', 'Delivery Status Changed'),
        ('delivery_address', 'Delivery Address Updated'),
        ('painting_created', 'Painting Created'),
        ('painting_updated', 'Painting Updated'),
        ('painting_published', 'Painting Published'),
        ('painting_unpublished', 'Painting Unpublished'),
        ('painting_archived', 'Painting Archived'),
        ('painting_deleted', 'Painting Deleted'),
        ('category_changed', 'Category Changed'),
        ('order_cancelled', 'Order Cancelled'),
        ('order_note', 'Order Note Added'),
        ('settings_changed', 'Gallery Settings Changed'),
        ('staff_login', 'Staff Signed In'),
        ('staff_login_failed', 'Staff Sign-in Failed'),
        ('staff_logout', 'Staff Signed Out'),
        ('staff_password_changed', 'Staff Password Changed'),
        ('staff_account_changed', 'Staff Account Changed'),
    ]

    user = models.ForeignKey(
        'accounts.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        verbose_name='user'
    )
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    model_name = models.CharField(max_length=50, db_index=True)
    object_id = models.CharField(max_length=36, db_index=True)
    object_repr = models.CharField(max_length=200)
    changed_field = models.CharField(max_length=50, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'audit log'
        verbose_name_plural = 'audit logs'
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.timestamp} - {self.action} on {self.object_repr} ({self.changed_field})"

