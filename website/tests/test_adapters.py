from unittest.mock import MagicMock, patch

from django.test import TestCase

from core.models import Customer, User
from website.adapters import CustomerSocialAccountAdapter


def _make_sociallogin(name, email):
    account = MagicMock()
    account.extra_data = {'name': name, 'email': email}
    sl = MagicMock()
    sl.account = account
    return sl


class CustomerSocialAccountAdapterTest(TestCase):
    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_sets_role_customer(self, mock_super):
        user = User.objects.create_user(username='g_user', password='!', email='g@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('G User', 'g@t.com'))
        user.refresh_from_db()
        self.assertEqual(user.role, 'customer')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_creates_customer_record(self, mock_super):
        user = User.objects.create_user(username='g_user2', password='!', email='g2@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Google User', 'g2@t.com'))
        customer = Customer.objects.get(account=user)
        self.assertEqual(customer.name, 'Google User')
        self.assertEqual(customer.email, 'g2@t.com')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_links_existing_customer_by_account(self, mock_super):
        user = User.objects.create_user(username='existing_g', password='!', email='ex@t.com')
        existing_customer = Customer.objects.create(name='Existing', phone='0917', account=user)
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Existing Updated', 'ex@t.com'))
        # Should update name, not create a second Customer
        self.assertEqual(Customer.objects.filter(account=user).count(), 1)
        existing_customer.refresh_from_db()
        self.assertEqual(existing_customer.name, 'Existing Updated')

    @patch('website.adapters.DefaultSocialAccountAdapter.save_user')
    def test_no_duplicate_customer_on_repeat_login(self, mock_super):
        user = User.objects.create_user(username='repeat_g', password='!', email='rep@t.com')
        mock_super.return_value = user
        adapter = CustomerSocialAccountAdapter(None)
        adapter.save_user(MagicMock(), _make_sociallogin('Repeat User', 'rep@t.com'))
        adapter.save_user(MagicMock(), _make_sociallogin('Repeat User', 'rep@t.com'))
        self.assertEqual(Customer.objects.filter(account=user).count(), 1)
