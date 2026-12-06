from django.urls import path

from . import views

app_name = 'faculty'

urlpatterns = [
    path('portal/', views.faculty_portal, name='portal'),
    path('assignments/', views.assignment_list, name='assignments'),
    path('assignments/<int:assignment_id>/delete/', views.assignment_delete, name='assignment_delete'),
]
