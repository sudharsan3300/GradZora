from django.urls import path
from . import views

urlpatterns = [
    path('', views.reports_home, name='reports_home'),
    path('students.csv', views.export_students_csv, name='export_students_csv'),
    path('attendance.csv', views.export_attendance_csv, name='export_attendance_csv'),
    path('predictions.csv', views.export_predictions_csv, name='export_predictions_csv'),
    path('students.xlsx', views.export_students_xlsx, name='export_students_xlsx'),
    path('students.pdf', views.export_students_pdf, name='export_students_pdf'),
    path('department.pdf', views.export_department_pdf, name='export_department_pdf'),
    path('student/<int:student_id>.pdf', views.export_individual_student_pdf, name='export_student_pdf'),
]
