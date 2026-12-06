from django.urls import path
from . import views

urlpatterns = [
    path('', views.attendance_home, name='attendance_home'),
    path('add/', views.attendance_add, name='attendance_add'),
    path('bulk/', views.attendance_bulk, name='attendance_bulk'),
    path('edit/<int:record_id>/', views.attendance_edit, name='attendance_edit'),
    path('delete/<int:record_id>/', views.attendance_delete, name='attendance_delete'),
]
