import secrets

from datetime import timedelta

from django.conf import settings
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from artworks.models import Artwork

User = get_user_model()


def generate_access_token():
    return secrets.token_urlsafe(32)


def generate_order_number():
    # Human-readable, unique-ish; final uniqueness enforced by DB + save retry.
    from django.utils.crypto import get_random_string
    date = timezone.now().strftime('%Y%m%d')
    return f"SATO-{date}-{get_random_string(6, allowed_chars='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')}"


class Order(models.Model):
    """
    Order representation for a customer purchase.
    Supports both authenticated customers and guests.
    """
    ORDER_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
        ('refunded', 'Refunded'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('cod', 'Cash on Delivery'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
        verbose_name='user'
    )
    order_number = models.CharField(max_length=32, unique=True, null=True, blank=True, db_index=True)
    access_token = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    customer_name = models.CharField(max_length=150, blank=True, default='', verbose_name='customer name')
    customer_email = models.EmailField(blank=True, default='', verbose_name='customer email')
    customer_phone = models.CharField(max_length=30, blank=True, default='', verbose_name='customer phone')
    customer_phone_normalized = models.CharField(
        blank=True,
        default='',
        max_length=15,
        db_index=True,
        verbose_name='normalized phone number',
        help_text='Canonical form +265XXXXXXXXX',
    )
    status = models.CharField(
        max_length=20,
        choices=ORDER_STATUS_CHOICES,
        default='pending'
    )
    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHOD_CHOICES,
        default='cod'
    )
    total_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name='total price'
    )
    delivery_charge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        verbose_name='delivery charge'
    )
    reservation_expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    reservation_released_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'order'
        verbose_name_plural = 'orders'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        # Normalize phone number to canonical form +265XXXXXXXXX
        if self.customer_phone:
            from orders.utils import normalize_phone_mw
            norm = normalize_phone_mw(self.customer_phone)
            if norm:
                self.customer_phone_normalized = norm
            else:
                self.customer_phone_normalized = ''

        # Normalize email to lowercase
        if self.customer_email:
            self.customer_email = self.customer_email.lower()

        if not self.access_token:
            for _ in range(5):
                token = generate_access_token()
                if not Order.objects.filter(access_token=token).exclude(pk=self.pk).exists():
                    self.access_token = token
                    break
            else:
                self.access_token = generate_access_token()
        if not self.order_number:
            for _ in range(10):
                number = generate_order_number()
                if not Order.objects.filter(order_number=number).exclude(pk=self.pk).exists():
                    self.order_number = number
                    break
            if not self.order_number:
                self.order_number = f"SATO-{timezone.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"
        if not self.reservation_expires_at and self.status in ('pending', 'processing'):
            minutes = int(getattr(settings, 'ORDER_RESERVATION_MINUTES', 60))
            base = self.created_at or timezone.now()
            self.reservation_expires_at = base + timedelta(minutes=minutes)
        super().save(*args, **kwargs)

    def __str__(self):
        who = self.customer_email or (self.user.email if self.user else 'guest')
        return f"Order {self.order_number or self.pk} - {who}"

    @property
    def is_paid(self):
        """Check if order has a confirmed paid payment record."""
        payment = getattr(self, 'payment', None)
        if payment:
            return payment.status == 'paid'
        # Fallback: COD orders are considered pending until confirmed
        return False

    @property
    def total_with_delivery(self):
        """Return total price including delivery charge."""
        return self.total_price + self.delivery_charge


class OrderItem(models.Model):
    """
    Snapshot of artwork at time of purchase.
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='order'
    )
    artwork = models.ForeignKey(
        Artwork,
        on_delete=models.PROTECT,
        related_name='order_items',
        verbose_name='artwork'
    )
    artwork_title = models.CharField(max_length=200, blank=True)
    artwork_reference = models.CharField(max_length=20, blank=True)
    quantity = models.PositiveIntegerField(default=1, verbose_name='quantity')
    price_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name='price at purchase'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'order item'
        verbose_name_plural = 'order items'

    def __str__(self):
        title = self.artwork_title or getattr(self.artwork, 'title', '')
        return f"{self.order_id} - {title} x {self.quantity}"

    @property
    def total_price(self):
        """Return the total price for this order item."""
        if self.price_snapshot is None:
            return 0
        return self.price_snapshot * (self.quantity or 0)
