from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from core.models import Customer


class CustomerSocialAccountAdapter(DefaultSocialAccountAdapter):
    """After Google sign-in: set role='customer', create or update linked Customer."""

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
