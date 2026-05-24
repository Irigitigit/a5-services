from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from core.models import Customer


class CustomerAccountAdapter(DefaultAccountAdapter):
    """Adapter for email/password account flows (signup + login via /signin/).

    Enforces role='customer' on all new signups — staff accounts are created
    exclusively by admins via the admin panel, never via the public form.
    Also controls post-login redirect for all allauth email/password logins.
    """

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        user.role = 'customer'
        if commit:
            user.save()
        return user

    def get_signup_redirect_url(self, request):
        from django.urls import reverse
        return reverse('website:inquiry_mine')

    def get_login_redirect_url(self, request):
        from django.urls import reverse
        # Staff/admin who happen to log in via /signin/ still go to /dashboard/
        if getattr(request.user, 'role', '') in ('staff', 'admin'):
            return reverse('core:dashboard')
        return reverse('website:inquiry_mine')


class CustomerSocialAccountAdapter(DefaultSocialAccountAdapter):
    """After Google sign-in: set role='customer', create or update linked Customer."""

    def get_login_redirect_url(self, request):
        """Send customers to their inquiry history, not the staff dashboard."""
        from django.urls import reverse
        return reverse('website:inquiry_mine')

    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form)
        user.role = 'customer'
        user.save(update_fields=['role'])

        extra = sociallogin.account.extra_data
        name  = extra.get('name', user.email)
        email = extra.get('email', '')

        customer, created = Customer.objects.get_or_create(
            account=user,
            defaults={'name': name, 'email': email, 'phone': ''},
        )
        if not created:
            changed = []
            if customer.name != name:
                customer.name = name
                changed.append('name')
            if customer.email != email:
                customer.email = email
                changed.append('email')
            if changed:
                customer.save(update_fields=changed)
        return user
