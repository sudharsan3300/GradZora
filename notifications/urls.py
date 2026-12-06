from django.urls import path

from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notification_center, name='center'),
    path('mark-all-read/', views.mark_all_read, name='mark_all_read'),
    path('<int:notification_id>/read/', views.mark_read, name='mark_read'),
    path('preferences/', views.update_preferences, name='preferences'),
]
