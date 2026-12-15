from django.urls import path

from . import views

app_name = 'shipping'

urlpatterns = [
    path('sites/', views.sites, name='sites'),
    path('offices/', views.offices, name='offices'),
    path('price/', views.price, name='price'),
]
