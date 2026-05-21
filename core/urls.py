from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('reports/sales/', views.report_sales, name='report_sales'),
    path('reports/products/', views.report_products, name='report_products'),
    path('reports/staff/', views.report_staff, name='report_staff'),
    path('reports/balances/', views.report_balances, name='report_balances'),
    path('reports/tents/', views.report_tents, name='report_tents'),
]
