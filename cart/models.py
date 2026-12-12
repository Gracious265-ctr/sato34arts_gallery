from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Q


class Cart(models.Model):
    """
    Shopping cart for a customer.
    One cart per user session/customer.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='cart',
        verbose_name='user'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'cart'
        verbose_name_plural = 'carts'
        ordering = ['-created_at']

    def __str__(self):
        return f"Cart for {self.user.email if self.user else 'anonymous'}"

    @property
    def total_items(self):
        """Return total number of items in the cart."""
        return sum(item.quantity for item in self.items.all())

    @property
    def total_price(self):
        """Return total price of all items in the cart."""
        return sum(item.total_price for item in self.items.all())


class CartItem(models.Model):
    """
    Individual item in the shopping cart.
    """
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='cart'
    )
    artwork = models.ForeignKey(
        'artworks.Artwork',
        on_delete=models.CASCADE,
        related_name='cart_items',
        verbose_name='artwork'
    )
    quantity = models.PositiveIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'cart item'
        verbose_name_plural = 'cart items'
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(fields=['cart', 'artwork'], name='unique_cart_artwork'),
            models.CheckConstraint(condition=Q(quantity=1), name='cart_item_quantity_one'),
        ]

    def clean(self):
        super().clean()
        if self.quantity != 1:
            raise ValidationError({'quantity': 'Original artworks are one-of-one; quantity must be 1.'})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.quantity} x {self.artwork.title}"

    @property
    def total_price(self):
        """Return the total price for this cart item."""
        return self.artwork.price * self.quantity
