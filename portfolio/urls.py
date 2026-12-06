from django.urls import path

from . import views

app_name = 'portfolio'

urlpatterns = [
    path('', views.portfolio_home, name='home'),
    path('student/<int:student_id>/', views.portfolio_home, name='student_view'),
    path('projects/add/', views.add_project, name='add_project'),
    path('certificates/add/', views.add_certificate, name='add_certificate'),
    path('achievements/add/', views.add_achievement, name='add_achievement'),
    path('projects/<int:project_id>/verify/', views.verify_project, name='verify_project'),
    path('certificates/<int:cert_id>/verify/', views.verify_certificate, name='verify_certificate'),
]
