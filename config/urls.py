from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('allauth.urls')),  # allauth owns all /accounts/* routes
    path('catalog/', include('rentals.urls')),   # tent type catalog CRUD
    path('catalog/', include('printing.urls')),  # services + variants catalog CRUD
    path('', include('website.urls')),
    path('', include('core.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
