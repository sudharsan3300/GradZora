from django.urls import path

from . import views

app_name = 'campusmind'

urlpatterns = [
    path('', views.assistant_home, name='home'),
    path('send/', views.send_message, name='send'),
    path('conversation/<int:conv_id>/delete/', views.delete_conversation, name='delete_conversation'),
    path('mock/start/', views.mock_interview_start, name='mock_start'),
    path('mock/<int:session_id>/evaluate/', views.mock_interview_evaluate, name='mock_evaluate'),
    path('resume-analyze/', views.resume_analyze, name='resume_analyze'),
]
