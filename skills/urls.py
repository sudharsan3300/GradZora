from django.urls import path

from . import views

app_name = 'skills'

urlpatterns = [
    path('', views.skills_hub, name='hub'),
    path('catalog/', views.skill_catalog, name='catalog'),
]
