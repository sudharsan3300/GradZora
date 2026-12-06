from django.urls import path

from . import views

app_name = 'learning'

urlpatterns = [
    path('', views.roadmap_home, name='roadmap_home'),
    path('student/<int:student_id>/', views.roadmap_home, name='student_roadmap'),
    path('goal/<int:goal_id>/status/', views.update_goal_status, name='update_goal_status'),
    path('student/<int:student_id>/resource/<int:resource_id>/progress/', views.update_resource_progress, name='update_progress'),
]
