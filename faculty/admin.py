from django.contrib import admin

from .models import FacultyMember, StudentAssignment


@admin.register(FacultyMember)
class FacultyMemberAdmin(admin.ModelAdmin):
    list_display = ('user', 'employee_id', 'department', 'designation', 'is_placement_coordinator')
    list_filter = ('department', 'is_placement_coordinator')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'employee_id', 'department')


@admin.register(StudentAssignment)
class StudentAssignmentAdmin(admin.ModelAdmin):
    list_display = ('faculty', 'student', 'academic_year', 'assigned_date', 'is_active')
    list_filter = ('academic_year', 'is_active')
    search_fields = ('faculty__user__username', 'student__name', 'student__register_number')
