from django.test import TestCase
from django.contrib.auth import get_user_model
from core.models import Customer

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


class CustomerModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='cust', password='p', role=User.Role.CUSTOMER)

    def test_create_customer_minimum_fields(self):
        c = Customer.objects.create(name='Juan dela Cruz', phone='09171234567')
        self.assertEqual(str(c), 'Juan dela Cruz')

    def test_email_is_optional(self):
        c = Customer.objects.create(name='Maria', phone='0917')
        self.assertEqual(c.email, '')

    def test_account_is_nullable(self):
        c = Customer.objects.create(name='Walk-in', phone='0917')
        self.assertIsNone(c.account)

    def test_link_to_user_account(self):
        c = Customer.objects.create(name='Juan', phone='0917', account=self.user)
        self.assertEqual(c.account, self.user)
        self.assertEqual(self.user.customer_profile, c)

    def test_has_timestamps(self):
        c = Customer.objects.create(name='Juan', phone='0917')
        self.assertIsNotNone(c.created_at)
        self.assertIsNotNone(c.updated_at)

    def test_user_deletion_nullifies_account_not_customer(self):
        """Deleting the linked User sets account=None; Customer row survives."""
        c = Customer.objects.create(name='Juan', phone='0917', account=self.user)
        self.user.delete()
        c.refresh_from_db()
        self.assertIsNone(c.account)
        # Customer row still exists — not cascade-deleted
        self.assertTrue(Customer.objects.filter(pk=c.pk).exists())
