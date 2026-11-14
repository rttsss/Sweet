from django.urls import path
from . import views


urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('profile/', views.profile, name='profile'),
    path('profile/bonus-points/redeem/', views.redeem_bonus_points, name='redeem_bonus_points'),
    path('logout/', views.user_logout, name='logout'),
]
