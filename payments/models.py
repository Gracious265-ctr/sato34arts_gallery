from django.db import models
from django.conf import settings
from orders.models import Order


class Payment(models.Model):
    """
    Payment record for an order.
    Gateway-independent; supports COD and online payments.
    """
    METHOD_CHOICES = [
        ('cod', 'Cash on Delivery'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('initiated', 'Initiated'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
        ('cancelled', 'Cancelled'),
    ]

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='payment',
        verbose_name='order'
    )
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default='cod')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default='MWK')
    transaction_reference = models.CharField(max_length=100, blank=True)
    gateway = models.CharField(max_length=50, blank=True)
    fee_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'payment'
        verbose_name_plural = 'payments'
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment for Order {self.order_id} ({self.get_method_display()}) - {self.status}"

    @property
    def is_paid(self):
        return self.status == 'paid'

    @property
    def net_amount(self):
        """Amount after gateway fee and refunds (for reporting)."""
        return self.amount - self.fee_amount - self.refund_amount


class PaymentAttempt(models.Model):
    """
    Tracks individual payment attempts (useful for online gateways/retries).
    """
    STATUS_CHOICES = [
        ('started', 'Started'),
        ('succeeded', 'Succeeded'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='payment'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='started')
    gateway = models.CharField(max_length=50, blank=True)
    transaction_reference = models.CharField(max_length=100, blank=True)
    response_message = models.TextField(blank=True)
    raw_response = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'payment attempt'
        verbose_name_plural = 'payment attempts'
        ordering = ['-created_at']

    def __str__(self):
        return f"Attempt {self.pk} for Payment {self.payment_id} - {self.status}"