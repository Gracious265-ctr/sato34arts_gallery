from decimal import Decimal

from django.urls import reverse

from artworks.models import Artwork, ArtworkImage, Category
from orders.models import Order, OrderItem
from system_audit.models import AuditLog

from .base import StaffTestBase, make_image


class PaintingStudioTests(StaffTestBase):
    def setUp(self):
        super().setUp()
        self.category = Category.objects.create(name='Paintings', slug='paintings')
        self.login_staff()

    def _form_data(self, **overrides):
        data = {
            'title': 'New Painting',
            'description': 'A lovely original.',
            'category': str(self.category.pk),
            'price': '150000.00',
            'medium': 'Oil on canvas',
            'dimensions': '60 x 80 cm',
            'year_created': '2024',
            'images-TOTAL_FORMS': '0',
            'images-INITIAL_FORMS': '0',
            'images-MIN_NUM_FORMS': '0',
            'images-MAX_NUM_FORMS': '1000',
        }
        data.update(overrides)
        return data

    def _make_painting(self, **kwargs):
        defaults = dict(
            title='Existing', description='d', category=self.category,
            price=Decimal('1000.00'), availability='available', publication='published',
        )
        defaults.update(kwargs)
        return Artwork.objects.create(**defaults)

    def test_create_painting_with_primary_and_additional_image(self):
        data = self._form_data(
            primary_photo=make_image('primary.jpg'),
            **{
                'images-TOTAL_FORMS': '1',
                'images-0-image': make_image('extra.jpg'),
                'images-0-caption': 'Front detail',
                'images-0-is_primary': 'on',
            },
        )
        resp = self.client.post(reverse('staff:painting_create'), data)
        self.assertEqual(resp.status_code, 302)
        painting = Artwork.objects.get(title='New Painting')
        self.assertTrue(painting.reference_code.startswith('SAT-'))
        self.assertEqual(painting.images.count(), 1)
        self.assertEqual(AuditLog.objects.filter(action='painting_created').count(), 1)

    def test_edit_painting(self):
        painting = self._make_painting()
        data = self._form_data(title='Edited title', price='2500.00')
        resp = self.client.post(reverse('staff:painting_edit', args=[painting.pk]), data)
        self.assertEqual(resp.status_code, 302)
        painting.refresh_from_db()
        self.assertEqual(painting.title, 'Edited title')
        self.assertEqual(painting.price, Decimal('2500.00'))
        self.assertEqual(AuditLog.objects.filter(action='painting_updated').count(), 1)

    def test_primary_image_uniqueness_surfaces_formset_error(self):
        painting = self._make_painting()
        ArtworkImage.objects.create(artwork=painting, image=make_image('first.jpg'), is_primary=True)
        existing = painting.images.first()
        data = self._form_data(**{
            'images-TOTAL_FORMS': '2',
            'images-INITIAL_FORMS': '1',
            'images-0-id': str(existing.pk),
            'images-0-is_primary': 'on',
            'images-1-image': make_image('second.jpg'),
            'images-1-is_primary': 'on',
        })
        resp = self.client.post(reverse('staff:painting_edit', args=[painting.pk]), data)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Only one primary image is allowed per artwork.')
        self.assertEqual(painting.images.count(), 1)

    def test_publish_unpublish_archive_rules(self):
        painting = self._make_painting(publication='draft')

        self.client.post(reverse('staff:painting_action', args=[painting.pk, 'publish']))
        painting.refresh_from_db()
        self.assertEqual(painting.publication, 'published')

        self.client.post(reverse('staff:painting_action', args=[painting.pk, 'unpublish']))
        painting.refresh_from_db()
        self.assertEqual(painting.publication, 'draft')

        self.client.post(reverse('staff:painting_action', args=[painting.pk, 'archive']))
        painting.refresh_from_db()
        self.assertEqual(painting.publication, 'archived')
        self.assertEqual(AuditLog.objects.filter(
            action__in=['painting_published', 'painting_unpublished', 'painting_archived']).count(), 3)

    def test_cannot_unpublish_reserved_or_sold(self):
        reserved = self._make_painting(availability='reserved')
        sold = self._make_painting(availability='sold', publication='archived')
        self.client.post(reverse('staff:painting_action', args=[reserved.pk, 'unpublish']))
        reserved.refresh_from_db()
        self.assertEqual(reserved.publication, 'published')
        self.client.post(reverse('staff:painting_action', args=[sold.pk, 'unpublish']))
        sold.refresh_from_db()
        self.assertEqual(sold.publication, 'archived')

    def test_delete_blocked_when_order_items_exist(self):
        painting = self._make_painting()
        order = Order.objects.create(
            customer_name='G', customer_email='g@example.com', customer_phone='0999000000',
            total_price=Decimal('1000.00'), delivery_charge=Decimal('0.00'), payment_method='cod',
        )
        OrderItem.objects.create(
            order=order, artwork=painting, artwork_title=painting.title,
            artwork_reference=painting.reference_code, quantity=1, price_snapshot=Decimal('1000.00'),
        )
        resp = self.client.post(reverse('staff:painting_delete', args=[painting.pk]), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Artwork.objects.filter(pk=painting.pk).exists())
        self.assertContains(resp, 'Archive it instead')

    def test_cannot_edit_price_while_reserved(self):
        painting = self._make_painting(availability='reserved', price=Decimal('1000.00'))
        data = self._form_data(title=painting.title, price='999.00')
        resp = self.client.post(reverse('staff:painting_edit', args=[painting.pk]), data)
        self.assertEqual(resp.status_code, 200)
        painting.refresh_from_db()
        self.assertEqual(painting.price, Decimal('1000.00'))
        self.assertContains(resp, 'cannot be changed while the painting is reserved')

    def test_list_search_filter_and_pagination(self):
        for i in range(25):
            self._make_painting(title=f'Bulk {i}', reference_code=f'SAT-{1000 + i}')
        self._make_painting(title='Hidden draft', publication='draft')
        resp = self.client.get(reverse('staff:painting_list'))
        self.assertEqual(len(resp.context['paintings']), 20)
        resp = self.client.get(reverse('staff:painting_list'), {'page': 2})
        self.assertEqual(resp.context['page_obj'].number, 2)
        resp = self.client.get(reverse('staff:painting_list'), {'q': 'Hidden'})
        self.assertEqual(len(resp.context['paintings']), 1)
        resp = self.client.get(reverse('staff:painting_list'), {'publication': 'draft'})
        self.assertEqual(len(resp.context['paintings']), 1)

    def test_image_validator_surfaces_as_form_error(self):
        data = self._form_data(**{
            'images-TOTAL_FORMS': '1',
            'images-0-image': make_image('tiny.jpg', size=(100, 100)),
        })
        resp = self.client.post(reverse('staff:painting_create'), data)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'at least 600 pixels')
        self.assertFalse(Artwork.objects.filter(title='New Painting').exists())

    def test_delete_allowed_without_order_items(self):
        painting = self._make_painting()
        self.client.post(reverse('staff:painting_delete', args=[painting.pk]))
        self.assertFalse(Artwork.objects.filter(pk=painting.pk).exists())
