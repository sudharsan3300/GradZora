from django.db import models
from students.models import Student
from academics.models import Subject


class PerformancePrediction(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='performance_predictions',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='performance_predictions',
    )
    average_marks = models.DecimalField(max_digits=6, decimal_places=2)
    predicted_marks = models.DecimalField(max_digits=6, decimal_places=2)
    performance_status = models.CharField(max_length=30)
    risk_level = models.CharField(max_length=20)
    prediction_date = models.DateTimeField(auto_now_add=True)

    # Additive explainable AI & evaluation metrics (safe defaults for existing DB rows)
    predicted_semester_marks = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    internal_marks_used = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    attendance_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    assessment_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    model_mae = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    model_rmse = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    model_r2 = models.DecimalField(
        max_digits=6, decimal_places=4, null=True, blank=True
    )
    training_samples = models.IntegerField(default=0)
    feature_contributions = models.JSONField(default=dict, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    model_notes = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.student.name} - {self.subject.subject_name} - {self.predicted_marks}"

    class Meta:
        ordering = ['-prediction_date']
        verbose_name = 'Performance Prediction'
        verbose_name_plural = 'Performance Predictions'
