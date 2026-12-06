from django.urls import path

from . import views

app_name = 'placements'

urlpatterns = [
    path('', views.placement_board, name='board'),
    path('apply/', views.apply_opportunity, name='apply'),
    path('my-applications/', views.my_applications, name='my_applications'),
    path('offers/<int:offer_id>/respond/', views.respond_offer, name='respond_offer'),
    path('officer/', views.officer_portal, name='officer_portal'),
    path('companies/', views.manage_companies, name='companies'),
    path('internships/add/', views.add_internship, name='add_internship'),
    path('jobs/add/', views.add_job, name='add_job'),
    path('applications/<int:app_id>/', views.manage_application, name='manage_application'),
    path('readiness/', views.readiness_directory, name='readiness'),
]
