from django.urls import path

from . import views

app_name = 'printing'

urlpatterns = [
    # ── Service collection: GET list, POST create ──────────────────────────────
    path('services/',                 views.service_list,       name='service_list'),
    # Service new form (GET only — POSTs to collection)
    path('services/new/',             views.service_new,        name='service_new'),
    # Service item: GET detail+variants, POST update
    path('services/<int:pk>/',        views.service_detail,     name='service_detail'),
    # Service edit form (GET only — POSTs to item)
    path('services/<int:pk>/edit/',   views.service_edit,       name='service_edit'),
    # Service delete: GET confirm, POST delete
    path('services/<int:pk>/delete/', views.service_delete,     name='service_delete'),

    # ── Variant collection: POST create ───────────────────────────────────────
    path('services/<int:service_pk>/variants/',
         views.variant_collection, name='variant_collection'),
    # Variant new form (GET only — POSTs to collection)
    path('services/<int:service_pk>/variants/new/',
         views.variant_new, name='variant_new'),
    # Variant item: GET redirects to edit, POST update
    path('services/<int:service_pk>/variants/<int:vpk>/',
         views.variant_detail, name='variant_detail'),
    # Variant edit form (GET only — POSTs to item)
    path('services/<int:service_pk>/variants/<int:vpk>/edit/',
         views.variant_edit, name='variant_edit'),
    # Variant delete: GET confirm, POST delete
    path('services/<int:service_pk>/variants/<int:vpk>/delete/',
         views.variant_delete, name='variant_delete'),

    # ── Print job POS ─────────────────────────────────────────────────────────
    path('print-jobs/',                        views.print_job_list,    name='print_job_list'),
    path('print-jobs/new/',                    views.print_job_new,     name='print_job_new'),
    path('print-jobs/<int:pk>/',               views.print_job_detail,  name='print_job_detail'),
    path('print-jobs/<int:pk>/pay/',           views.print_job_pay,     name='print_job_pay'),
    path('print-jobs/<int:pk>/receipt/',       views.print_job_receipt, name='print_job_receipt'),
    path('print-jobs/<int:pk>/status/',        views.print_job_status,  name='print_job_status'),
]
