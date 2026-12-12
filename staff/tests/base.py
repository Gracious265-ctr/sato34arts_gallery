import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

User = get_user_model()


class MediaMixin:
    """Give each test class a throw-away MEDIA_ROOT."""

    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix='sat34arts-test-media-')
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)


class StaffTestBase(MediaMixin, TestCase):
    @classmethod
    def setUpClass(cls):
        cls._hash_override = override_settings(
            PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
        )
        cls._hash_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._hash_override.disable()

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.staff = User.objects.create_user(
            username='staff', email='staff@example.com', password='pass12345', is_staff=True,
        )
        self.superuser = User.objects.create_user(
            username='owner', email='owner@example.com', password='pass12345',
            is_staff=True, is_superuser=True,
        )
        self.customer = User.objects.create_user(
            username='customer', email='customer@example.com', password='pass12345',
        )

    def login_staff(self, user=None):
        self.client.force_login(user or self.staff)


def make_image(name='test.jpg', size=(800, 600), fmt='JPEG', content_type='image/jpeg'):
    buf = BytesIO()
    Image.new('RGB', size, (120, 80, 40)).save(buf, format=fmt)
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type=content_type)
