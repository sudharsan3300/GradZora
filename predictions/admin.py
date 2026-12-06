
from django.contrib import admin
from .models import PerformancePrediction


@admin.register(PerformancePrediction)
class PerformancePredictionAdmin(admin.ModelAdmin):

    list_display = (
        'student',
        'subject',
        'average_marks',
        'predicted_marks',
        'performance_status',
        'risk_level',
        'prediction_date'
    )

    list_filter = (
        'performance_status',
        'risk_level',
        'prediction_date'
    )

    search_fields = (
        'student__name',
        'student__register_number',
        'subject__subject_name'
    )

    readonly_fields = ('prediction_date',)
