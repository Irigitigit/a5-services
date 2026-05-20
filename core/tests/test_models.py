from django.test import TestCase
from django.contrib.auth import get_user_model

User = get_user_model()


class UserModelTest(TestCase):
    def test_create_admin_user(self):
        user = User.objects.create_user(
            username='admin1', password='pass', role=User.Role.ADMIN
        )
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertFalse(user.is_available)

    def test_create_staff_user(self):
        user = User.objects.create_user(
            username='staff1', password='pass', role=User.Role.STAFF
        )
        self.assertEqual(user.role, User.Role.STAFF)

    def test_default_role_is_staff(self):
        user = User.objects.create_user(username='u', password='p')
        self.assertEqual(user.role, User.Role.STAFF)

    def test_is_available_defaults_false(self):
        user = User.objects.create_user(username='u2', password='p')
        self.assertFalse(user.is_available)

    def test_toggle_is_available(self):
        user = User.objects.create_user(username='u3', password='p')
        user.is_available = True
        user.save()
        user.refresh_from_db()
        self.assertTrue(user.is_available)

    def test_create_customer_user(self):
        user = User.objects.create_user(
            username='cust1', password='pass', role=User.Role.CUSTOMER
        )
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_available)
