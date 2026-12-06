from django.contrib import admin

from .models import AcademicAlert, FacultyProfile


@admin.register(FacultyProfile)
class FacultyProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'department', 'designation', 'employee_id')
    list_filter = ('role', 'department')
    search_fields = ('user__username', 'user__first_name', 'employee_id', 'department')


@admin.register(AcademicAlert)
class AcademicAlertAdmin(admin.ModelAdmin):
    list_display = ('student', 'subject', 'alert_type', 'severity', 'metric_value', 'is_resolved', 'updated_at')
    list_filter = ('alert_type', 'severity', 'is_resolved')
    search_fields = ('student__name', 'student__register_number', 'title')
