from django.urls import path

from . import views

app_name = 'activities'

urlpatterns = [
    path('', views.activity_list, name='list'),
    path('submit/', views.submit_activity, name='submit'),
    path('<int:activity_id>/', views.activity_detail, name='detail'),
]
