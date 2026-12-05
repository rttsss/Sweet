from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('cart/', views.cart_detail, name='cart_detail'),
    path('cart/add/<int:product_id>/', views.cart_add, name='cart_add'),
    path('cart/change/<int:variant_id>/', views.cart_change, name='cart_change'),
    path('cart/clear/', views.cart_clear, name='cart_clear'),
    path('cart/checkout/', views.checkout, name='checkout'),
    path('orders/<uuid:order_id>/success/', views.order_success, name='order_success'),
    path('payments/yookassa/webhook/', views.payment_webhook, name='payment_webhook'),
    path('catalog/', views.catalog, name='catalog'),
    path('cakes/', views.cake_list, name='cakes'),
    path('cakes/<slug:slug>/', views.cake_detail, name='cake_detail'),
    path('desserts/', views.dessert_list, name='desserts'),
    path('desserts/<slug:slug>/', views.dessert_detail, name='dessert_detail'),
    path('drinks/', views.drink_list, name='drinks'),
    path('drinks/<slug:slug>/', views.drink_detail, name='drink_detail'),
    path('game/', views.game, name='game'),
    path('game/start/', views.game_start, name='game_start'),
    path('game/finish/', views.game_finish, name='game_finish'),
    path('reviews/<int:review_id>/delete/', views.delete_review, name='delete_review'),
]
