from django.urls import path

from . import views

app_name = 'rentals'

urlpatterns = [
    # Collection: list (GET) + create (POST)
    path('tent-types/',                  views.tent_type_list,   name='tent_type_list'),
    # New form (GET only — submits to collection URL)
    path('tent-types/new/',              views.tent_type_new,    name='tent_type_new'),
    # Item: detail redirect (GET) + update (POST)
    path('tent-types/<int:pk>/',         views.tent_type_detail, name='tent_type_detail'),
    # Edit form (GET only — submits to item URL)
    path('tent-types/<int:pk>/edit/',    views.tent_type_edit,   name='tent_type_edit'),
    # Delete: confirm (GET) + do delete (POST)
    path('tent-types/<int:pk>/delete/',  views.tent_type_delete, name='tent_type_delete'),

    # ── Rental order POS ──────────────────────────────────────────────────────
    path('rental-orders/',              views.rental_order_list,   name='rental_order_list'),
    path('rental-orders/new/',          views.rental_order_new,    name='rental_order_new'),
    path('rental-orders/<int:pk>/',     views.rental_order_detail, name='rental_order_detail'),
    path('rental-orders/<int:pk>/pay/', views.rental_order_pay,    name='rental_order_pay'),
]
