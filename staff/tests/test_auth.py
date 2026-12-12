from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse

from .base import StaffTestBase

User = get_user_model()


class StudioAuthTests(StaffTestBase):
    def _post_login(self, email, password, **extra):
        data = {'email': email, 'password': password}
        data.update(extra)
        return self.client.post(reverse('staff:login'), data)

    def test_login_succeeds_for_active_staff(self):
        resp = self._post_login('staff@example.com', 'pass12345')
        self.assertRedirects(resp, reverse('staff:dashboard'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_identical_generic_failure_for_every_bad_credential(self):
        inactive = User.objects.create_user(
            username='inactive', email='inactive@example.com', password='pass12345',
            is_staff=True, is_active=False,
        )
        cases = [
            ('staff@example.com', 'wrong-password'),
            ('unknown@example.com', 'pass12345'),
            ('inactive@example.com', 'pass12345'),
            ('customer@example.com', 'pass12345'),
        ]
        for email, password in cases:
            with self.subTest(email=email):
                cache.clear()
                self.client.cookies.clear()
                resp = self._post_login(email, password)
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, 'Invalid email or password.')
                self.assertNotIn('_auth_user_id', self.client.session)

    def test_next_is_honoured_only_for_safe_studio_paths(self):
        resp = self._post_login('staff@example.com', 'pass12345', next='https://evil.example.com/')
        self.assertRedirects(resp, reverse('staff:dashboard'))

        self.client.post(reverse('staff:logout'))
        resp = self._post_login('staff@example.com', 'pass12345', next='/cart/')
        self.assertRedirects(resp, reverse('staff:dashboard'))

        self.client.post(reverse('staff:logout'))
        resp = self._post_login('staff@example.com', 'pass12345', next='/studio/reports/')
        self.assertRedirects(resp, reverse('staff:reports'))

    def test_throttling_returns_429_and_logs_without_secrets(self):
        with self.assertLogs('studio.auth', level='WARNING') as captured:
            for _ in range(6):
                resp = self._post_login('staff@example.com', 'wrong-password')
        self.assertEqual(resp.status_code, 429)
        output = '\n'.join(captured.output)
        self.assertNotIn('staff@example.com', output)
        self.assertNotIn('wrong-password', output)
        self.assertIn('email_hash=', output)

    def test_throttle_cannot_be_bypassed_by_rotating_session(self):
        for _ in range(6):
            self.client.cookies.clear()
            resp = self._post_login('staff@example.com', 'wrong-password')
        self.assertEqual(resp.status_code, 429)

    @override_settings(TRUSTED_PROXY_COUNT=0)
    def test_throttle_cannot_be_bypassed_by_x_forwarded_for(self):
        for i in range(6):
            resp = self._post_login(
                'staff@example.com', 'wrong-password', HTTP_X_FORWARDED_FOR=f'10.0.0.{i}',
            )
        self.assertEqual(resp.status_code, 429)

    def test_logout_is_post_only(self):
        self.login_staff()
        self.assertEqual(self.client.get(reverse('staff:logout')).status_code, 405)
        resp = self.client.post(reverse('staff:logout'))
        self.assertRedirects(resp, reverse('staff:login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_password_change_keeps_current_session(self):
        self.login_staff()
        resp = self.client.post(reverse('staff:password_change'), {
            'old_password': 'pass12345',
            'new_password1': 'A-new-strong-pass-42',
            'new_password2': 'A-new-strong-pass-42',
        })
        self.assertRedirects(resp, reverse('staff:dashboard'))
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('A-new-strong-pass-42'))
        self.assertEqual(self.client.get(reverse('staff:dashboard')).status_code, 200)

    def test_password_change_rejects_weak_password(self):
        self.login_staff()
        resp = self.client.post(reverse('staff:password_change'), {
            'old_password': 'pass12345',
            'new_password1': '123',
            'new_password2': '123',
        })
        self.assertEqual(resp.status_code, 200)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('pass12345'))

    def test_password_change_invalidates_other_sessions(self):
        other = Client()
        other.force_login(self.staff)
        self.login_staff()
        self.client.post(reverse('staff:password_change'), {
            'old_password': 'pass12345',
            'new_password1': 'A-new-strong-pass-42',
            'new_password2': 'A-new-strong-pass-42',
        })
        self.assertEqual(other.get(reverse('staff:dashboard')).status_code, 404)
