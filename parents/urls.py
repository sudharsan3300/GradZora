from django.urls import path

from . import views

app_name = 'parents'

urlpatterns = [
    path('guardians/', views.guardian_requests, name='guardian_requests'),
    path('guardians/<int:link_id>/verify/', views.verify_guardian_link, name='verify_guardian'),
]
