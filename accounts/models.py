from django.contrib.auth.models import User
from django.db import models

from academics.models import Subject
from students.models import Student


class FacultyProfile(models.Model):
    ROLE_ADMIN = 'ADMIN'
    ROLE_FACULTY = 'FACULTY'
    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Administrator'),
        (ROLE_FACULTY, 'Faculty'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='faculty_profile',
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_FACULTY,
    )
    employee_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
    )
    department = models.CharField(max_length=50, blank=True, default='')
    designation = models.CharField(
        max_length=80,
        blank=True,
        default='Assistant Professor',
    )
    phone = models.CharField(max_length=20, blank=True, default='')
    assigned_subjects = models.ManyToManyField(
        Subject,
        blank=True,
        related_name='assigned_faculty',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_admin(self):
        return self.role == self.ROLE_ADMIN or self.user.is_superuser

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"


class AcademicAlert(models.Model):
    TYPE_LOW_ATTENDANCE = 'LOW_ATTENDANCE'
    TYPE_HIGH_RISK = 'HIGH_RISK'
    TYPE_MODERATE_RISK = 'MODERATE_RISK'

    ALERT_TYPES = [
        (TYPE_LOW_ATTENDANCE, 'Low Attendance (< 75%)'),
        (TYPE_HIGH_RISK, 'High Academic Risk'),
        (TYPE_MODERATE_RISK, 'Moderate Academic Risk'),
    ]

    SEVERITY_CRITICAL = 'CRITICAL'
    SEVERITY_WARNING = 'WARNING'
    SEVERITY_INFO = 'INFO'

    SEVERITY_CHOICES = [
        (SEVERITY_CRITICAL, 'Critical'),
        (SEVERITY_WARNING, 'Warning'),
        (SEVERITY_INFO, 'Info'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='alerts',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='alerts',
    )
    alert_type = models.CharField(max_length=30, choices=ALERT_TYPES)
    severity = models.CharField(
        max_length=15,
        choices=SEVERITY_CHOICES,
        default=SEVERITY_WARNING,
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    metric_value = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )
    is_read = models.BooleanField(default=False)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['is_resolved', '-updated_at']
        indexes = [
            models.Index(fields=['is_resolved', 'is_read']),
            models.Index(fields=['alert_type', 'severity']),
        ]

    def __str__(self):
        return f"{self.student.name} - {self.title}"
