from django.contrib.auth.models import User
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

from faculty.models import FacultyMember
from skills.models import Skill
from students.models import Student


class ActivityCategory(models.Model):
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True, default='')
    icon = models.CharField(max_length=16, blank=True, default='★')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'Activity Categories'

    def __str__(self):
        return self.name


class StudentActivity(models.Model):
    STATUS_PENDING = 'Pending'
    STATUS_APPROVED = 'Approved'
    STATUS_REJECTED = 'Rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending Verification'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    LEVEL_CHOICES = [
        ('Department', 'Department / Club'),
        ('College', 'College / Institutional'),
        ('State', 'State / Inter-Collegiate'),
        ('National', 'National'),
        ('International', 'International'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='activities',
    )
    title = models.CharField(max_length=160)
    category = models.ForeignKey(
        ActivityCategory,
        on_delete=models.PROTECT,
        related_name='activities',
    )
    date = models.DateField(default=timezone.localdate)
    organizer = models.CharField(max_length=140, blank=True, default='')
    level = models.CharField(max_length=25, choices=LEVEL_CHOICES, default='College')
    description = models.TextField()
    skills_gained = models.ManyToManyField(Skill, blank=True, related_name='activities')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-created_at']
        verbose_name_plural = 'Student Activities'

    def __str__(self):
        return f"{self.student.register_number} - {self.title} ({self.status})"


class ActivityEvidence(models.Model):
    activity = models.ForeignKey(
        StudentActivity,
        on_delete=models.CASCADE,
        related_name='evidences',
    )
    file = models.FileField(
        upload_to='activity_evidence/%Y/%m/',
        validators=[FileExtensionValidator(['pdf', 'png', 'jpg', 'jpeg', 'webp'])],
    )
    caption = models.CharField(max_length=160, blank=True, default='')
    uploaded_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_date']

    def __str__(self):
        return f"Evidence for {self.activity.title}"


class ActivityVerification(models.Model):
    DECISION_APPROVED = 'Approved'
    DECISION_REJECTED = 'Rejected'
    DECISION_CHOICES = [
        (DECISION_APPROVED, 'Approved'),
        (DECISION_REJECTED, 'Rejected'),
    ]

    activity = models.ForeignKey(
        StudentActivity,
        on_delete=models.CASCADE,
        related_name='verifications',
    )
    faculty = models.ForeignKey(
        FacultyMember,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_verifications',
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_activities',
    )
    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)
    feedback = models.TextField(blank=True, default='')
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-verified_at']

    def __str__(self):
        return f"{self.activity.title} -> {self.decision}"
