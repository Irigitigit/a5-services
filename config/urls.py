from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

from core.views import RoleAwareLoginView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Override the login URL so authenticated users are redirected to dashboard
    path('accounts/login/', RoleAwareLoginView.as_view(), name='login'),
    path('accounts/', include('django.contrib.auth.urls')),  # remaining staff auth (logout, etc.)
    path('accounts/', include('allauth.urls')),               # social routes
    path('catalog/', include('rentals.urls')),                # tent type catalog CRUD
    path('catalog/', include('printing.urls')),               # services + variants catalog CRUD
    path('', include('website.urls')),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
