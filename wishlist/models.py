from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Wishlist(models.Model):
    """
    Wishlist for a customer.
    One wishlist per user.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='wishlist',
        verbose_name='user'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'wishlist'
        verbose_name_plural = 'wishlists'

    def __str__(self):
        return f"Wishlist for {self.user.email}"


class WishlistItem(models.Model):
    """
    Individual item in the wishlist.
    """
    wishlist = models.ForeignKey(
        Wishlist,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='wishlist'
    )
    artwork = models.ForeignKey(
        'artworks.Artwork',
        on_delete=models.CASCADE,
        related_name='wishlist_items',
        verbose_name='artwork'
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'wishlist item'
        verbose_name_plural = 'wishlist items'
        unique_together = ('wishlist', 'artwork')

    def __str__(self):
        return f"{self.artwork.reference_code} in wishlist"

    @property
    def total_price(self):
        """Return the total price for this wishlist item."""
        return self.artwork.price