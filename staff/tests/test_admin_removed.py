from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from io import StringIO
import os
from unittest.mock import patch

User = get_user_model()


class DjangoAdminRemovedTests(TestCase):
    def test_admin_app_not_installed(self):
        self.assertNotIn('django.contrib.admin', settings.INSTALLED_APPS)

    def test_admin_url_is_gone(self):
        self.assertEqual(self.client.get('/admin/').status_code, 404)
        self.assertEqual(self.client.get('/admin/login/').status_code, 404)

    def test_createsuperuser_still_works(self):
        with patch.dict(os.environ, {'DJANGO_SUPERUSER_PASSWORD': 'A-strong-pass-42'}):
            call_command(
                'createsuperuser', interactive=False,
                email='newowner@example.com', username='newowner', stdout=StringIO(),
            )
        owner = User.objects.get(email='newowner@example.com')
        self.assertTrue(owner.is_superuser)
        self.assertTrue(owner.is_staff)
