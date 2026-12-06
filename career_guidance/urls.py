from django.urls import path

from . import views

app_name = 'career_guidance'

urlpatterns = [
    path('', views.career_studio, name='studio'),
    path('student/<int:student_id>/', views.career_studio, name='student_studio'),
    path('student/<int:student_id>/generate/', views.generate_recommendations, name='generate'),
    path('student/<int:student_id>/roadmap/<int:career_id>/', views.adopt_career_roadmap, name='adopt_roadmap'),
]
