from decimal import Decimal

from django.urls import reverse

from artworks.models import Artwork, Category
from system_audit.models import AuditLog

from .base import StaffTestBase


class CategoryStudioTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.login_staff()

    def test_create_category(self):
        resp = self.client.post(reverse('staff:category_create'), {
            'name': 'Sculpture', 'slug': '', 'description': 'Three dimensional', 'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        category = Category.objects.get(name='Sculpture')
        self.assertEqual(category.slug, 'sculpture')
        self.assertEqual(AuditLog.objects.filter(action='category_changed').count(), 1)

    def test_edit_category(self):
        category = Category.objects.create(name='Old', slug='old')
        resp = self.client.post(reverse('staff:category_edit', args=[category.pk]), {
            'name': 'New name', 'slug': 'new-name', 'description': '', 'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        category.refresh_from_db()
        self.assertEqual(category.name, 'New name')

    def test_deactivate_category(self):
        category = Category.objects.create(name='Toggle', slug='toggle', is_active=True)
        self.client.post(reverse('staff:category_toggle', args=[category.pk]))
        category.refresh_from_db()
        self.assertFalse(category.is_active)

    def test_delete_blocked_when_in_use(self):
        category = Category.objects.create(name='Used', slug='used')
        Artwork.objects.create(
            title='Used painting', description='d', category=category,
            price=Decimal('1000.00'), availability='available', publication='published',
        )
        resp = self.client.post(reverse('staff:category_delete', args=[category.pk]), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Category.objects.filter(pk=category.pk).exists())
        self.assertContains(resp, 'cannot be deleted')

    def test_delete_unused_category(self):
        category = Category.objects.create(name='Unused', slug='unused')
        self.client.post(reverse('staff:category_delete', args=[category.pk]))
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())
