from django.http import HttpResponseForbidden


class AdminRoleMiddleware:
    """
    Block non-admin users from accessing the Django /admin/ panel.

    Superusers are always allowed (emergency access).
    Users with role='admin' are allowed.
    All other authenticated users (staff, customer) get a 403.
    Unauthenticated users are left alone — Django admin handles its own
    login redirect for anonymous visitors.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith('/admin/')
            and request.user.is_authenticated
            and not request.user.is_superuser
            and getattr(request.user, 'role', None) != 'admin'
        ):
            return HttpResponseForbidden(
                "<h1>403 Forbidden</h1>"
                "<p>The Django admin panel is restricted to administrators only.</p>"
            )
        return self.get_response(request)
