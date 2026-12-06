from django.urls import path

from parents.views import parent_portal

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('portal/student/', views.student_portal, name='portal_student'),
    path('portal/parent/', parent_portal, name='portal_parent'),
]
