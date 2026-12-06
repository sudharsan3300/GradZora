
from django.contrib import admin
from .models import Student

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'register_number',
        'name',
        'email',
        'department',
        'year',
        'semester',
        'section',
    )

    search_fields = ('register_number', 'name', 'email')

    list_filter = ('department', 'year', 'semester', 'section')
