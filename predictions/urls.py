from django.urls import path
from . import views

app_name = 'predictions'

urlpatterns = [
    path('', views.prediction_home, name='prediction_home'),
    path('generate/', views.generate_student_prediction, name='generate_prediction'),
    path('batch/', views.batch_predict, name='batch_predict'),
    path('<int:prediction_id>/', views.prediction_detail, name='prediction_detail'),
]
