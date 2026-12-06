from django.contrib import admin

from .models import Achievement, Certificate, Project


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'technologies', 'is_verified', 'created_at')
    list_filter = ('is_verified',)
    search_fields = ('title', 'technologies', 'student__name', 'student__register_number')


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ('certificate_name', 'student', 'issuer', 'issue_date', 'is_verified')
    list_filter = ('is_verified', 'issuer')
    search_fields = ('certificate_name', 'issuer', 'student__name', 'student__register_number')


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'achievement_type', 'date', 'is_verified')
    list_filter = ('achievement_type', 'is_verified')
    search_fields = ('title', 'student__name', 'student__register_number')
