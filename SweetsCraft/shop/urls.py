from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('catalog/', views.catalog, name='catalog'),
    path('cakes/', views.cake_list, name='cakes'),
    path('cakes/<slug:slug>/', views.cake_detail, name='cake_detail'),
    path('desserts/', views.dessert_list, name='desserts'),
    path('desserts/<slug:slug>/', views.dessert_detail, name='dessert_detail'),
    path('drinks/', views.drink_list, name='drinks'),
    path('drinks/<slug:slug>/', views.drink_detail, name='drink_detail'),
    path('reviews/<int:review_id>/delete/', views.delete_review, name='delete_review'),
]
