from django.contrib import admin

from .models import ActivityCategory, ActivityEvidence, ActivityVerification, StudentActivity


@admin.register(ActivityCategory)
class ActivityCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'icon', 'is_active')
    search_fields = ('name',)


@admin.register(StudentActivity)
class StudentActivityAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'category', 'level', 'date', 'status')
    list_filter = ('status', 'category', 'level')
    search_fields = ('title', 'student__name', 'student__register_number')


@admin.register(ActivityEvidence)
class ActivityEvidenceAdmin(admin.ModelAdmin):
    list_display = ('activity', 'file', 'uploaded_date')


@admin.register(ActivityVerification)
class ActivityVerificationAdmin(admin.ModelAdmin):
    list_display = ('activity', 'faculty', 'reviewed_by', 'decision', 'verified_at')
    list_filter = ('decision',)
