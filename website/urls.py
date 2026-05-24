from django.urls import path

from . import views

app_name = 'website'

urlpatterns = [
    # Customer auth
    path('signin/', views.CustomerLoginView.as_view(), name='customer_login'),

    # Public pages
    path('',                views.landing_page,    name='landing'),
    path('services/',       views.services_page,   name='services'),
    path('contact/',        views.contact_page,    name='contact'),
    path('contact/thanks/', views.contact_thanks,  name='contact_thanks'),

    # Inquiry form submission (POST)
    path('inquiry/submit/', views.inquiry_submit,  name='inquiry_submit'),

    # Customer history — listed before <int:pk> patterns for clarity
    path('inquiries/mine/',                   views.inquiry_mine,             name='inquiry_mine'),
    path('inquiries/mine/<int:pk>/',          views.inquiry_mine_detail,      name='inquiry_mine_detail'),
    path('inquiries/mine/<int:pk>/reply/',    views.inquiry_customer_reply,   name='inquiry_customer_reply'),

    # Staff inquiry management
    path('inquiries/',                  views.inquiry_list,    name='inquiry_list'),
    path('inquiries/<int:pk>/',         views.inquiry_detail,  name='inquiry_detail'),
    path('inquiries/<int:pk>/reply/',   views.inquiry_reply,   name='inquiry_reply'),
    path('inquiries/<int:pk>/status/',  views.inquiry_status,  name='inquiry_status'),
    path('inquiries/<int:pk>/convert/', views.inquiry_convert, name='inquiry_convert'),
]
