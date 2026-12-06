from django.contrib import admin

from .models import (
    Marks,
    Assessment,
    AssessmentPattern,
    AssessmentComponent,
    StudentComponentMark,
)


@admin.register(Marks)
class MarksAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'subject',
        'internal_marks',
        'semester_marks',
        'total_marks',
    )

    list_filter = ('subject',)

    search_fields = (
        'student__name',
        'student__register_number',
        'subject__subject_name',
    )


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'subject',
        'assessment_type',
        'marks_obtained',
        'maximum_marks',
        'assessment_date',
    )

    list_filter = (
        'assessment_type',
        'assessment_date',
    )


@admin.register(AssessmentPattern)
class AssessmentPatternAdmin(admin.ModelAdmin):

    list_display = (
        'subject',
        'pattern_type',
        'internal_max_marks',
        'semester_max_marks',
    )


@admin.register(AssessmentComponent)
class AssessmentComponentAdmin(admin.ModelAdmin):

    list_display = (
        'pattern',
        'component_name',
        'component_type',
        'maximum_marks',
    )


@admin.register(StudentComponentMark)
class StudentComponentMarkAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'component',
        'marks_obtained',
        'created_at',
    )

    search_fields = (
        'student__name',
        'student__register_number',
        'component__component_name',
    )