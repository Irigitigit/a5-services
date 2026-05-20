from django.test import TestCase
from django.contrib.auth import get_user_model

User = get_user_model()


class UserModelTest(TestCase):
    def test_create_admin_user(self):
        user = User.objects.create_user(
            username='admin1', password='pass', role='admin'
        )
        self.assertEqual(user.role, 'admin')
        self.assertFalse(user.is_available)

    def test_create_staff_user(self):
        user = User.objects.create_user(
            username='staff1', password='pass', role='staff'
        )
        self.assertEqual(user.role, 'staff')

    def test_default_role_is_staff(self):
        user = User.objects.create_user(username='u', password='p')
        self.assertEqual(user.role, 'staff')

    def test_is_available_defaults_false(self):
        user = User.objects.create_user(username='u2', password='p')
        self.assertFalse(user.is_available)

    def test_toggle_is_available(self):
        user = User.objects.create_user(username='u3', password='p')
        user.is_available = True
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_available)
