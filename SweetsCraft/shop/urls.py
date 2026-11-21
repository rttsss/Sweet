from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('catalog/', views.catalog, name='catalog'),
    path('cakes/', views.cake_list, name='cakes'),
    path('desserts/', views.dessert_list, name='desserts'),
    path('drinks/', views.drink_list, name='drinks'),
]
