from django.urls import reverse

from .base import StaffTestBase


class LegacyStaffUrlTests(StaffTestBase):
    def test_old_staff_urls_301_for_admins(self):
        self.login_staff()
        cases = [
            ('/orders/admin/dashboard/', reverse('staff:dashboard')),
            ('/orders/admin/financial-report/', reverse('staff:reports')),
            ('/orders/list/', reverse('staff:order_list')),
            ('/system-audit/admin/logs/', reverse('staff:audit_list')),
        ]
        for old, new in cases:
            with self.subTest(old=old):
                resp = self.client.get(old)
                self.assertEqual(resp.status_code, 301)
                self.assertEqual(resp['Location'], new)

    def test_old_studio_paintings_url_is_the_new_page(self):
        self.login_staff()
        self.assertEqual(self.client.get('/studio/paintings/').status_code, 200)

    def test_old_staff_urls_404_for_anonymous_and_customers(self):
        for old in ('/orders/admin/dashboard/', '/orders/admin/financial-report/',
                    '/orders/list/', '/system-audit/admin/logs/'):
            with self.subTest(old=old):
                self.assertEqual(self.client.get(old).status_code, 404)
        self.client.force_login(self.customer)
        for old in ('/orders/admin/dashboard/', '/orders/admin/financial-report/',
                    '/orders/list/', '/system-audit/admin/logs/'):
            with self.subTest(old=old, who='customer'):
                self.assertEqual(self.client.get(old).status_code, 404)
